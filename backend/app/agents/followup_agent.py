from app.agents.client import call_structured_tool
from app.agents.prompts.followup_question import FOLLOWUP_QUESTION_SYSTEM_PROMPT
from app.agents.tools.followup_tool import GENERATE_FOLLOWUP_QUESTIONS_TOOL


def run(missing_fields: list[str]) -> dict:
    user_content = f"Missing fields, in priority order: {missing_fields}"
    return call_structured_tool(
        system_prompt=FOLLOWUP_QUESTION_SYSTEM_PROMPT,
        user_content=user_content,
        tool=GENERATE_FOLLOWUP_QUESTIONS_TOOL,
        effort="medium",
        max_tokens=1024,
    )
