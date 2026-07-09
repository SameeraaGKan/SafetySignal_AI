GENERATE_FOLLOWUP_QUESTIONS_TOOL = {
    "name": "generate_followup_questions",
    "description": (
        "Given a list of missing PV fields, generate only the 1-2 most important, simplest "
        "possible follow-up questions to ask the reporter. Do not ask about everything that "
        "is missing — psychology matters, and too many questions reduce completion. Phrase "
        "each question gently, in plain language, with no medical jargon."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "minItems": 0,
                "maxItems": 2,
                "items": {
                    "type": "object",
                    "properties": {
                        "missing_field": {"type": "string"},
                        "question_text": {"type": "string"},
                    },
                    "required": ["missing_field", "question_text"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["questions"],
        "additionalProperties": False,
    },
}
