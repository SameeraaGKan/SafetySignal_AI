from app.agents.client import call_structured_tool
from app.agents.prompts.entity_extraction import ENTITY_EXTRACTION_SYSTEM_PROMPT
from app.agents.tools.extraction_tool import EXTRACT_PV_FIELDS_TOOL


def run(narrative_text: str) -> dict:
    return call_structured_tool(
        system_prompt=ENTITY_EXTRACTION_SYSTEM_PROMPT,
        user_content=narrative_text,
        tool=EXTRACT_PV_FIELDS_TOOL,
        effort="medium",
        max_tokens=4096,
    )
