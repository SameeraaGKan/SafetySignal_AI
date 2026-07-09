"""The fixed guided-intake question sequence. This is the deterministic slot state
machine referenced in the plan: it decides WHICH field to ask about next; the empathy
agent LLM call only decides HOW to phrase that question."""

SLOTS: list[dict] = [
    {"name": "suspect_product_name", "description": "What medicine was taken?"},
    {"name": "product_start_date", "description": "When was the medicine started?"},
    {"name": "event_description", "description": "What reaction or side effect happened?"},
    {"name": "event_start_date", "description": "When did the symptoms begin?"},
    {"name": "hospitalized", "description": "Was the patient hospitalized or did they visit urgent care/the ER?"},
    {"name": "medicine_stopped", "description": "Did the patient stop taking the medicine?"},
    {"name": "improved_after_stopping", "description": "Did the reaction improve afterward?"},
    {
        "name": "reporter_relationship",
        "description": "Who is reporting this — are you the patient, a caregiver, a doctor, nurse, or pharmacist?",
    },
]

SLOT_ORDER = [slot["name"] for slot in SLOTS]
SLOT_BY_NAME = {slot["name"]: slot for slot in SLOTS}


def first_slot() -> dict:
    return SLOTS[0]


def next_slot_after(current_slot: str | None) -> dict | None:
    if current_slot is None:
        return SLOTS[0]
    try:
        idx = SLOT_ORDER.index(current_slot)
    except ValueError:
        return SLOTS[0]
    if idx + 1 >= len(SLOTS):
        return None
    return SLOTS[idx + 1]
