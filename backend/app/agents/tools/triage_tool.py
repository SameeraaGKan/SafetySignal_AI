TRIAGE_REPORT_TOOL = {
    "name": "triage_report",
    "description": (
        "Classify a pharmacovigilance report's seriousness and category. This is a safety "
        "triage classification, not a medical or diagnostic judgment."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "triage_categories": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": [
                        "serious",
                        "non_serious",
                        "urgent_medical_concern",
                        "product_quality_complaint",
                        "medication_error",
                        "pregnancy_lactation_exposure",
                        "overdose_misuse",
                        "lack_of_efficacy",
                        "duplicate_report",
                        "followup_report",
                    ],
                },
                "description": "All categories that apply; a report can carry multiple.",
            },
            "seriousness_flag": {"type": "string", "enum": ["non_serious", "serious", "urgent"]},
            "seriousness_criteria_hit": {
                "type": "array",
                "items": {
                    "type": "string",
                    "enum": [
                        "death",
                        "hospitalization",
                        "life_threatening",
                        "disability",
                        "birth_defect",
                        "other_medically_important",
                    ],
                },
            },
            "show_emergency_warning": {
                "type": "boolean",
                "description": "True if the narrative describes symptoms needing immediate emergency care (e.g. difficulty breathing, chest pain, severe allergic reaction, fainting).",
            },
            "reasoning": {"type": "string", "description": "One or two sentences explaining the triage decision."},
        },
        "required": [
            "triage_categories",
            "seriousness_flag",
            "seriousness_criteria_hit",
            "show_emergency_warning",
            "reasoning",
        ],
        "additionalProperties": False,
    },
}
