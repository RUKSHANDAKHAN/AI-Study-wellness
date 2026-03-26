# wellness_logic.py

def get_wellness_actions(mood):
    actions = {
        "happy": [
            {"title": "Deep Focus Study", "type": "study", "time": "45 min"},
            {"title": "Challenge Yourself", "type": "motivation"}
        ],
        "stressed": [
            {"title": "2-Minute Breathing", "type": "breathing"},
            {"title": "Light Revision", "type": "study", "time": "20 min"}
        ],
        "anxious": [
            {"title": "Grounding Exercise", "type": "grounding"},
            {"title": "Short Notes Reading", "type": "study", "time": "15 min"}
        ],
        "sad": [
            {"title": "Motivation Boost", "type": "motivation"},
            {"title": "Easy Task", "type": "study", "time": "15 min"}
        ],
        "tired": [
            {"title": "Power Break", "type": "break"},
            {"title": "Reschedule Study", "type": "reschedule"}
        ]
    }
    return actions.get(mood, [])