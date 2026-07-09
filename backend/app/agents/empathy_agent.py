from app.agents.client import MODEL, cached_system, client
from app.agents.prompts.empathy_intake import EMPATHY_INTAKE_SYSTEM_PROMPT

EMERGENCY_KEYWORDS = [
    "can't breathe",
    "cannot breathe",
    "difficulty breathing",
    "trouble breathing",
    "chest pain",
    "fainted",
    "fainting",
    "passed out",
    "unconscious",
    "severe allergic",
    "throat closing",
    "anaphylaxis",
    "suicidal",
]


def detect_emergency_language(text: str) -> bool:
    lowered = text.lower()
    return any(keyword in lowered for keyword in EMERGENCY_KEYWORDS)


def generate_next_message(
    *,
    transcript: list[dict],
    next_slot_name: str,
    next_slot_description: str,
    user_just_said: str,
) -> str:
    """Non-streaming empathy-agent turn. `transcript` is a list of {role, content} dicts
    (already-persisted history); this call decides how to phrase the next question for
    `next_slot_name`, which the deterministic slot state machine has already chosen."""
    instruction = (
        f"The reporter just said: \"{user_just_said}\"\n\n"
        f"The next piece of information you need is: {next_slot_name} — {next_slot_description}.\n"
        "Write only your next message to the reporter, following the system rules."
    )
    messages = [*transcript, {"role": "user", "content": instruction}]
    response = client.messages.create(
        model=MODEL,
        max_tokens=512,
        system=cached_system(EMPATHY_INTAKE_SYSTEM_PROMPT),
        output_config={"effort": "medium"},
        messages=messages,
    )
    text_parts = [block.text for block in response.content if block.type == "text"]
    return "".join(text_parts).strip()
