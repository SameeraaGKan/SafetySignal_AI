from app.agents.client import call_text
from app.agents.prompts.narrative_generation import NARRATIVE_GENERATION_SYSTEM_PROMPT


def run(narrative_text: str, extracted_fields: dict) -> str:
    user_content = (
        f"Original narrative:\n{narrative_text}\n\n"
        f"Structured fields (JSON):\n{extracted_fields}\n\n"
        "Write the case narrative paragraph now."
    )
    return call_text(
        system_prompt=NARRATIVE_GENERATION_SYSTEM_PROMPT,
        user_content=user_content,
        temperature=0.4,
        max_tokens=1024,
    )
