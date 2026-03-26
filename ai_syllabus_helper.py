# ai_syllabus_helper.py

def generate_ai_suggestion(syllabus):
    if not syllabus:
        return "Upload your syllabus to get AI study suggestions."

    total_chapters = 0
    completed_chapters = 0

    for module in syllabus:
        for chapter in module.get('chapters', []):
            total_chapters += 1
            if chapter.get('completed'):
                completed_chapters += 1

    if total_chapters == 0:
        return "No chapters found in syllabus."

    progress_percent = (completed_chapters / total_chapters) * 100

    if completed_chapters == 0:
        return "Start with the earliest chapter to build momentum."
    elif progress_percent < 30:
        return "You're at an early stage. Focus on short chapters today."
    elif progress_percent < 70:
        return "Good progress! Try one medium or difficult chapter."
    else:
        return "Excellent work! Focus on revision and practice."