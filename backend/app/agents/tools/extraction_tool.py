EXTRACT_PV_FIELDS_TOOL = {
    "name": "extract_pv_fields",
    "description": (
        "Extract structured pharmacovigilance fields from the reporter narrative and chat "
        "transcript. Only extract what is explicitly stated or clearly implied; use null for "
        "anything not mentioned. Never guess or fabricate a value."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "reporter_relationship": {
                "type": "string",
                "enum": ["self", "parent", "caregiver", "spouse", "healthcare_professional", "other"],
                "description": "The relationship of the person reporting to the patient.",
            },
            "patient": {
                "type": "object",
                "properties": {
                    "initials": {"type": ["string", "null"]},
                    "age": {"type": ["number", "null"]},
                    "age_unit": {"type": ["string", "null"], "enum": ["years", "months", "days", None]},
                    "sex": {"type": ["string", "null"], "enum": ["male", "female", "other", "unknown", None]},
                    "confidence": {"type": "number", "description": "0-1 confidence in this extraction."},
                },
                "required": ["initials", "age", "age_unit", "sex", "confidence"],
                "additionalProperties": False,
            },
            "products": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "product_name": {"type": "string"},
                        "dose": {"type": ["string", "null"]},
                        "route": {"type": ["string", "null"]},
                        "frequency": {"type": ["string", "null"]},
                        "start_date": {"type": ["string", "null"], "description": "ISO 8601 date or null."},
                        "stop_date": {"type": ["string", "null"], "description": "ISO 8601 date or null."},
                        "indication": {"type": ["string", "null"]},
                        "suspect_flag": {"type": "boolean", "description": "True if this is the suspect product, false if concomitant."},
                        "confidence": {"type": "number"},
                    },
                    "required": [
                        "product_name",
                        "dose",
                        "route",
                        "frequency",
                        "start_date",
                        "stop_date",
                        "indication",
                        "suspect_flag",
                        "confidence",
                    ],
                    "additionalProperties": False,
                },
            },
            "events": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "event_term": {"type": "string", "description": "Short plain-language name for the reaction/event."},
                        "event_description": {"type": "string"},
                        "event_start_date": {"type": ["string", "null"], "description": "ISO 8601 date or null."},
                        "outcome": {
                            "type": ["string", "null"],
                            "enum": [
                                "recovered",
                                "recovering",
                                "not_recovered",
                                "recovered_with_sequelae",
                                "fatal",
                                "unknown",
                                None,
                            ],
                        },
                        "hospitalized": {"type": ["boolean", "null"]},
                        "confidence": {"type": "number"},
                    },
                    "required": [
                        "event_term",
                        "event_description",
                        "event_start_date",
                        "outcome",
                        "hospitalized",
                        "confidence",
                    ],
                    "additionalProperties": False,
                },
            },
            "concomitant_medications": {"type": "array", "items": {"type": "string"}},
            "medicine_stopped": {"type": ["boolean", "null"]},
            "improved_after_stopping": {"type": ["boolean", "null"]},
        },
        "required": [
            "reporter_relationship",
            "patient",
            "products",
            "events",
            "concomitant_medications",
            "medicine_stopped",
            "improved_after_stopping",
        ],
        "additionalProperties": False,
    },
}
