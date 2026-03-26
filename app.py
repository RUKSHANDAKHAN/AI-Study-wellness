from flask import Flask, render_template, request, redirect, session, url_for, send_from_directory
from datetime import datetime
from collections import defaultdict
from datetime import date, timedelta
import os
import PyPDF2, random, re, json
from werkzeug.utils import secure_filename
from ai_syllabus_helper import generate_ai_suggestion

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
USER_WELLNESS_FILE = os.path.join(BASE_DIR, "data", "user_wellness.json")

MOOD_STRESS_MAP = {
    'Happy': 20,
    'Normal': 40,
    'Sad': 60,
    'Stressed': 80
}

DAILY_AFFIRMATIONS = [
    "You are doing better than you think.",
    "Small progress is still progress.",
    "You are capable of handling today.",
    "Your effort matters.",
    "You don’t need to be perfect to succeed."
]

DAILY_ACTIVITIES = [
    "Drink a full glass of water 💧",
    "Stretch your arms for 30 seconds 🤸",
    "Take 5 deep breaths 🌬️",
    "Write one thing you’re grateful for ✨",
    "Close your eyes and relax for 1 minute 😌"
]

STOP_WORDS = {
    'the','is','are','was','were','and','or','of','to','in',
    'on','for','with','as','by','an','a','at','from','that'
}
app = Flask(__name__)
app.secret_key = "mindlearn_secret_key"
user_moods ={}
user_full_syllabus ={}
mood_streak = defaultdict(int)
last_mood_date = {}
user_text_notes= {}
def default_wellness():
    return {
        "stress_score": 0,
        "mood_streak": 0,
        "last_mood": None,
        "affirmations_seen": [],
        "last_checkin": None,
        "reflections": []
    }

if os.path.exists(USER_WELLNESS_FILE):
    with open(USER_WELLNESS_FILE, "r", encoding="utf-8") as f:
        user_wellness = defaultdict(default_wellness, json.load(f))
else:
    user_wellness = defaultdict(default_wellness)

USER_FILE = "users.txt"

def user_exists(username):
    if not os.path.exists(USER_FILE):
        return False
    with open(USER_FILE, "r") as f:
        for line in f:
            u, p = line.strip().split(",")
            if u == username:
                return True
    return False


def check_user(username, password):
    if not os.path.exists(USER_FILE):
        return False
    with open(USER_FILE, "r") as f:
        for line in f:
            u, p = line.strip().split(",")
            if u == username and p == password:
                return True
    return False

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS ={'pdf','txt'}
app.config['UPLOAD_FOLDER']=UPLOAD_FOLDER

def update_wellness(username, mood):
    data = user_wellness[username]

    if data["last_mood"] == mood:
        data["mood_streak"] += 1
    else:
        data["mood_streak"] = 1

    if mood in ["Stressed", "Sad"]:
        data["stress_score"] += 2
    elif mood == "Normal":
        data["stress_score"] += 1
    elif mood == "Happy":
        data["stress_score"] = max(0, data["stress_score"] - 2)

    data["last_mood"] = mood
    data["last_checkin"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_affirmation(mood):
    affirmations = {
        "Happy": [
            "Keep going! You're doing great 🌟",
            "Use this positive energy to grow further 🚀"
        ],
        "Normal": [
            "Consistency beats motivation 💪",
            "You're on the right track 📘"
        ],
        "Stressed": [
            "Pause. Breathe. You are capable 🫂",
            "Progress matters more than perfection 🌱"
        ],
        "Sad": [
            "It's okay to slow down 💙",
            "You are not alone. Keep moving gently 🌈"
        ]
    }
    return random.choice(affirmations.get(mood, ["You are doing your best 🤍"]))

@app.route('/')
def home():
    return render_template('index.html')

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if user_exists(username):
            return render_template("signup.html", error="User already exists")

        with open(USER_FILE, "a") as f:
            f.write(f"{username},{password}\n")

        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if check_user(username, password):
            session["username"] = username
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="Wrong username or password")

    return render_template("login.html")

@app.route("/dashboard")
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']

    # Get all moods of this user
    moods = user_moods.get(username, [])
    if moods:
      last_mood = moods[-1]['mood']
      last_time = moods[-1]['time']
    else:
      last_mood = "No mood recorded"
      last_time = ""

    # Render the dashboard with username and mood history
    return render_template('dashboard.html', username=username, last_mood=last_mood,last_time=last_time)

@app.route("/mood", methods=["GET", "POST"])
def mood():
    if 'username' not in session:
        return redirect(url_for('login'))
    username = session['username']

    today = date.today()  # Make sure today is defined first

    if request.method == 'POST':
        selected_mood = request.form['mood']

        # Initialize user's mood history if not present
        if username not in user_moods:
            user_moods[username] = []

        # Append the new mood with timestamp
        user_moods[username].append({
            'mood': selected_mood,
            'time': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

        # Update streak and last_mood_date
        if username in last_mood_date and last_mood_date[username] == today:
            pass  # Already checked in today
        else:
            mood_streak[username] += 1
            last_mood_date[username] = today
            update_wellness(username, selected_mood)

        # Get affirmation for this mood
        affirmation = get_affirmation(selected_mood)

        return render_template('mood_result.html', mood=selected_mood, affirmation=affirmation)

    # ---------------- GET REQUEST ----------------
    # Show mood selection form
    return render_template('mood.html')
@app.route('/study')
def study():
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']
    moods = user_moods.get(username, [])

    if moods:
        last_entry = moods[-1]
        last_mood = last_entry['mood']
        last_time = last_entry['time']

        if last_mood == 'Happy':
            advice = "Focus on challenging topics and practice problems."
        elif last_mood == 'Normal':
            advice = "Revise key concepts for 20–30 minutes."
        elif last_mood == 'Stressed':
            advice = "Take a short break, then do light study."
        elif last_mood == 'Sad':
            advice = "Relax a bit and revise flashcards or notes."
        else:
            advice = "Start your study session."
    else:
        last_mood = "No mood recorded"
        last_time = ""
        advice = "Start your study session."

    # 🔹 Get uploaded notes
    files = []
    if os.path.exists(app.config['UPLOAD_FOLDER']):
        files = os.listdir(app.config['UPLOAD_FOLDER'])

    return render_template(
        'study.html',
        username=username,
        last_mood=last_mood,
        last_time=last_time,
        advice=advice,
        files=files
    )
@app.route('/ask_ai', methods=['POST'])
def ask_ai():
    if 'username' not in session:
        return redirect(url_for('login'))

    question = request.form.get('question', '').lower()

    notes_text = ""

    if os.path.exists(app.config['UPLOAD_FOLDER']):
      for file in os.listdir(app.config['UPLOAD_FOLDER']):
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], file)

        # Read TXT files
        if file.endswith('.txt'):
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                notes_text += f.read().lower() + " "

        # Read PDF files
        elif file.endswith('.pdf'):
            try:
                with open(file_path, 'rb') as pdf_file:
                    reader = PyPDF2.PdfReader(pdf_file)
                    for page in reader.pages:
                        notes_text += page.extract_text().lower() + " "
            except:
                pass
    # Simple AI logic
    if not notes_text:
        answer = "No text notes found. Please upload TXT notes for AI help."
    elif question in notes_text:
        answer = "Your notes contain information related to your question. Review the relevant section."
    else:
        answer = "I couldn't find an exact match in your notes. Try rephrasing your question."

    return render_template(
        'ai_answer.html',
        question=question,
        answer=answer
    )
@app.route('/logout')
def logout():
    session.pop('username', None)  # remove username from session
    return redirect(url_for('login'))  # go back to login page

# ----------------- NEW UPLOAD NOTES ROUTE -----------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/upload_notes', methods=['GET', 'POST'])
def upload_notes():
    if 'username' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':

        # ---------------- FILE UPLOAD ----------------
        file = request.files.get('file')
        if file and file.filename != '' and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            return redirect(url_for('my_notes'))

        # ---------------- TEXT NOTES ----------------
        text_notes = request.form.get('text_notes', '').strip()
        if text_notes:
            os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

            # Save typed notes as a TXT file
            filename = f"note_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(text_notes)

            return redirect(url_for('my_notes'))

    return render_template('upload_notes.html')
#  Route to serve uploaded files


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/my_notes')
def my_notes():
    if 'username' not in session:
        return redirect(url_for('login'))

    upload_folder = app.config['UPLOAD_FOLDER']
    os.makedirs(upload_folder, exist_ok=True)

    # Get all notes (files + text notes saved as .txt)
    notes = sorted(os.listdir(upload_folder), reverse=True)

    return render_template('my_notes.html', notes=notes)

@app.route('/delete/<filename>', methods=['POST'])
def delete_file(filename):
    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if os.path.exists(path):
        os.remove(path)
    return redirect(url_for('my_notes'))

@app.route('/view_text/<filename>')
def view_text_note(filename):
    if 'username' not in session:
        return redirect(url_for('login'))

    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)

    if not os.path.exists(file_path):
        return "Note not found", 404

    # Read original text file
    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
        original_text = f.read().replace("\n", "<br>")

    # Check if highlighted version exists
    highlight_path = os.path.join(
        app.config['UPLOAD_FOLDER'],
        filename + "_highlights.json"
    )

    if os.path.exists(highlight_path):
        with open(highlight_path, 'r', encoding='utf-8') as f:
            content = json.load(f).get("content", original_text)
    else:
        content = original_text

    return render_template(
        'view_text_note.html',
        filename=filename,
        content=content
    )

@app.route('/save_highlights/<filename>', methods=['POST'])
def save_highlight(filename):
    if 'username' not in session:
        return {"message": "Unauthorized"}, 401

    data = request.get_json()
    highlighted_content = data.get('content', '')

    highlight_file = os.path.join(
        app.config['UPLOAD_FOLDER'],
        filename + "_highlights.json"
    )

    with open(highlight_file, 'w', encoding='utf-8') as f:
        json.dump({"content": highlighted_content}, f)

    return {"message": "Highlights saved successfully 💾"}

@app.route('/delete_highlights/<filename>', methods=['POST'])
def delete_highlights(filename):
    if 'username' not in session:
        return {"message": "Unauthorized"}, 401

    highlight_file = os.path.join(
        app.config['UPLOAD_FOLDER'],
        filename + "_highlights.json"
    )

    if os.path.exists(highlight_file):
        os.remove(highlight_file)

    return {"message": "Highlights deleted successfully 🗑️"}

@app.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'username' not in session:
        return redirect(url_for('login'))

    # ---------------- STEP 1: FILE SELECTION ----------------
    if request.method == 'GET':
        files = []
        if os.path.exists(app.config['UPLOAD_FOLDER']):
            files = [f for f in os.listdir(app.config['UPLOAD_FOLDER']) if f.endswith('.pdf')]
        return render_template('quiz_select.html', files=files)

    # ---------------- STEP 2: START QUIZ ----------------
    if 'selected_file' in request.form:
        selected_file = request.form['selected_file']
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], selected_file)

        notes_text = ""
        with open(file_path, 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            for page in reader.pages:
                text = page.extract_text()
                if text:
                    notes_text += text + " "

        # Split into sentences
        sentences = re.split(r'[.!?]', notes_text)
        sentences = [s.strip() for s in sentences if len(s.split()) > 6]
        random.shuffle(sentences)

        # Global word pool (for wrong answers)
        all_words = re.findall(r'\b[a-zA-Z]{5,}\b', notes_text)
        all_words = [w for w in all_words if w.lower() not in STOP_WORDS]

        MAX_QUESTIONS = 10
        selected_sentences = sentences[:MAX_QUESTIONS]

        quiz_data = []

        for s in selected_sentences:
            words = s.split()
            if len(words) > 18:
                words = words[:18]

            # Words from sentence → ONLY for correct answer
            question_words = [w for w in words if w.lower() not in STOP_WORDS and len(w) > 4]
            if not question_words:
                continue

            correct_answer = random.choice(question_words)

            # Wrong options → from entire PDF, excluding question words
            wrong_pool = list(set(all_words) - set(question_words))
            if len(wrong_pool) < 3:
                continue

            wrong_options = random.sample(wrong_pool, 3)

            options = wrong_options + [correct_answer]
            random.shuffle(options)

            # Create blank in question
            question_words_display = words.copy()
            question_words_display[words.index(correct_answer)] = "_____"

            quiz_data.append({
                'question': " ".join(question_words_display),
                'options': options,
                'answer': correct_answer
            })

        session['quiz_data'] = quiz_data
        return render_template('quiz.html', quiz=quiz_data)

    # ---------------- STEP 3: SUBMIT QUIZ ----------------
    quiz_data = session.get('quiz_data', [])
    score = 0
    results = []

    for i, q in enumerate(quiz_data):
        user_answer = request.form.get(f"q{i}")
        correct = q['answer']

        if user_answer == correct:
            score += 1

        results.append({
            'question': q['question'],
            'your_answer': user_answer,
            'correct_answer': correct,
            'correct': user_answer == correct
        })

    return render_template(
        'quiz_result.html',
        score=score,
        total=len(quiz_data),
        results=results
    )
@app.route('/syllabus_upload', methods=['GET', 'POST'])
def syllabus_upload():
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']
    file_path = f"data/syllabus_{username}.json"

    # Load existing syllabus
    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            user_full_syllabus[username] = json.load(f)
    else:
        user_full_syllabus[username] = []

    pasted_text = ""

    if request.method == 'POST':
        uploaded_file = request.files.get('file')
        content = ""

        # Handle uploaded file or pasted text
        if uploaded_file and uploaded_file.filename.endswith(('.txt', '.pdf')):
            if uploaded_file.filename.endswith('.txt'):
                content = uploaded_file.read().decode('utf-8')
            else:
                reader = PyPDF2.PdfReader(uploaded_file)
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        content += text + "\n"
        else:
            content = request.form.get('syllabus_text', '').strip()

        pasted_text = content

        if content:
            user_full_syllabus[username] = []
            current_module = None
            module_counter = 1

            lines = content.splitlines()
            for line in lines:
                line = line.strip()
                if not line:
                    continue

                # Module line
                if line.lower().startswith("module"):
                    current_module = {
                        'type': 'module',
                        'name': line,
                        'chapters': []
                    }
                    user_full_syllabus[username].append(current_module)

                # Chapter line
                elif line[0].isdigit() or line.startswith('-') or line.startswith('*'):
                    if current_module is None:
                        current_module = {
                            'type': 'module',
                            'name': f"Module {module_counter}",
                            'chapters': []
                        }
                        user_full_syllabus[username].append(current_module)
                        module_counter += 1

                    chapter_name = line.lstrip('-* ').strip()
                    chapter_data = {
                        'chapter': chapter_name,
                        'estimated_time': '1h',
                        'completed': False
                    }
                    current_module['chapters'].append(chapter_data)

            # Save permanently
            os.makedirs("data", exist_ok=True)
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(user_full_syllabus[username], f, indent=2)

        return redirect(url_for('syllabus_upload'))

    # GET request
    syllabus_data = user_full_syllabus.get(username, [])
    ai_suggestion = generate_ai_suggestion(syllabus_data)

    return render_template(
        "syllabus_upload.html",
        syllabus=syllabus_data,
        username=username,
        pasted_text=pasted_text,
        ai_suggestion=ai_suggestion
    )
@app.route('/update_chapter_status', methods=['POST'])
def update_chapter_status():
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']
    file_path = f"data/syllabus_{username}.json"

    if os.path.exists(file_path):
        with open(file_path, "r", encoding="utf-8") as f:
            syllabus = json.load(f)
    else:
        syllabus = []

    module_name = request.form.get('module_name')
    for module in syllabus:
        if module['name'] == module_name:
            for idx, chapter in enumerate(module['chapters']):
                # Checkbox names: completed_0, completed_1, ...
                chapter['completed'] = f'completed_{idx}' in request.form

    # Save back to JSON
    os.makedirs("data", exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(syllabus, f, indent=2)

    # Update in-memory variable too
    user_full_syllabus[username] = syllabus

    return redirect(url_for('syllabus_upload'))

@app.route('/wellness', methods=['GET', 'POST'])
def wellness():
    if 'username' not in session:
        return redirect(url_for('login'))

    username = session['username']

    # ---------------- LOAD WELLNESS DATA ----------------
    if os.path.exists(USER_WELLNESS_FILE):
        with open(USER_WELLNESS_FILE, "r", encoding="utf-8") as f:
            user_wellness_data = json.load(f)
    else:
        user_wellness_data = {}

    # Ensure user has a record
    if username not in user_wellness_data:
        user_wellness_data[username] = {
            "reflections": [],
            "stress_score": 50,
            "last_mood": "Normal",
            "mood_streak": 0,
            "last_checkin": None
        }

    data = user_wellness_data[username]

    # -------------------- HANDLE REFLECTION SUBMISSION --------------------
    if request.method == 'POST':
        reflection_text = request.form.get('wellness_note', '').strip()
        if reflection_text:
            today_str = date.today().strftime("%Y-%m-%d")
            data['reflections'].append({
                'date': today_str,
                'text': reflection_text
            })
            # Optionally reduce stress slightly
            data['stress_score'] = max(0, data.get('stress_score', 0) - 1)

            # ----- SAVE BACK TO FILE -----
            user_wellness_data[username] = data
            os.makedirs("data", exist_ok=True)
            with open(USER_WELLNESS_FILE, "w", encoding="utf-8") as f:
                json.dump(user_wellness_data, f, indent=2)

        return redirect(url_for('wellness'))

    # -------------------- LAST MOOD & STREAK --------------------
    last_mood = data.get("last_mood", "Normal")
    last_checkin_str = data.get("last_checkin")
    today = date.today()

    last_checkin_date = None
    if last_checkin_str:
        last_checkin_date = datetime.strptime(last_checkin_str, "%Y-%m-%d %H:%M:%S").date()

    # Update streak
    if last_checkin_date == today - timedelta(days=1):
        data["mood_streak"] += 1
    elif last_checkin_date != today:
        data["mood_streak"] = 1

    streak = data["mood_streak"]

    # -------------------- MENTAL WELLNESS SCORE --------------------
    if last_mood == 'Happy' and streak >= 3:
        score = "🌟 Strong Mental State"
    elif last_mood == 'Normal' and streak >= 2:
        score = "🌤 Balanced Mental State"
    else:
        score = "🌱 Needs Care & Support"

    # -------------------- STRESS LEVEL --------------------
    stress_map = {'Happy': 20, 'Normal': 40, 'Sad': 60, 'Stressed': 80}
    stress_level = max(0, stress_map.get(last_mood, 50) - streak * 2)

    # -------------------- AFFIRMATION --------------------
    affirmations = {
        'Happy': ["Keep shining, your positivity is powerful.", "Your energy lifts you higher every day."],
        'Normal': ["You are balanced and capable.", "Steady progress is still progress."],
        'Sad': ["This feeling will pass, you are not alone.", "Be gentle with yourself today."],
        'Stressed': ["Breathe. You are doing better than you think.", "One step at a time is enough."]
    }
    affirmation = random.choice(affirmations.get(last_mood, affirmations['Normal']))

    # -------------------- DAILY WELLNESS ACTIVITY --------------------
    activities = [
        "💧 Drink a glass of water slowly and mindfully.",
        "🧘 Stretch your arms and shoulders for 30 seconds.",
        "📝 Write one thing you did well today.",
        "🌿 Take 5 deep breaths and relax your jaw.",
        "🚶 Walk for 2 minutes and observe your surroundings."
    ]
    daily_activity = activities[today.day % len(activities)]

    # -------------------- REFLECTION HISTORY --------------------
    reflection_history = data.get('reflections', [])

    # -------------------- UPDATE LAST CHECKIN --------------------
    data["last_checkin"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    user_wellness_data[username] = data
    with open(USER_WELLNESS_FILE, "w", encoding="utf-8") as f:
        json.dump(user_wellness_data, f, indent=2)

    return render_template(
        'wellness.html',
        last_mood=last_mood,
        streak=streak,
        score=score,
        stress_level=stress_level,
        affirmation=affirmation,
        daily_activity=daily_activity,
        reflection_history=reflection_history,
        reflection_text=""  # keeps textarea empty after submit
    )
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=10000)