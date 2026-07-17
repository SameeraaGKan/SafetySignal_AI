from app.agents.client import call_structured_tool
from app.agents.prompts.case_validity import CASE_VALIDITY_SYSTEM_PROMPT
from app.agents.tools.validity_tool import CHECK_CASE_VALIDITY_TOOL


def run(narrative_text: str, extracted_fields: dict) -> dict:
    user_content = (
        f"Original narrative:\n{narrative_text}\n\n"
        f"Extracted structured fields (JSON):\n{extracted_fields}"
    )
    return call_structured_tool(
        system_prompt=CASE_VALIDITY_SYSTEM_PROMPT,
        user_content=user_content,
        tool=CHECK_CASE_VALIDITY_TOOL,
        temperature=0.1,
        max_tokens=1024,
    )
