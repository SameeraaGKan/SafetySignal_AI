CHECK_CASE_VALIDITY_TOOL = {
    "name": "check_case_validity",
    "description": (
        "Determine whether this report contains the four minimum elements of a valid "
        "individual case safety report: an identifiable patient, an identifiable reporter, "
        "a suspect product, and an adverse event."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "identifiable_patient": {"type": "boolean"},
            "identifiable_reporter": {"type": "boolean"},
            "suspect_product_present": {"type": "boolean"},
            "adverse_event_present": {"type": "boolean"},
            "is_minimum_viable_case": {"type": "boolean"},
            "reasoning": {"type": "string", "description": "One sentence explaining the determination."},
        },
        "required": [
            "identifiable_patient",
            "identifiable_reporter",
            "suspect_product_present",
            "adverse_event_present",
            "is_minimum_viable_case",
            "reasoning",
        ],
        "additionalProperties": False,
    },
}
