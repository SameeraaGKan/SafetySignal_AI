from app.agents.client import call_structured_tool
from app.agents.prompts.seriousness_triage import SERIOUSNESS_TRIAGE_SYSTEM_PROMPT
from app.agents.tools.triage_tool import TRIAGE_REPORT_TOOL


def run(narrative_text: str, extracted_fields: dict) -> dict:
    user_content = (
        f"Original narrative:\n{narrative_text}\n\n"
        f"Extracted structured fields (JSON):\n{extracted_fields}"
    )
    return call_structured_tool(
        system_prompt=SERIOUSNESS_TRIAGE_SYSTEM_PROMPT,
        user_content=user_content,
        tool=TRIAGE_REPORT_TOOL,
        temperature=0.1,
        max_tokens=1536,
    )
