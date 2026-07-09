import anthropic

from app.config import settings

MODEL = "claude-sonnet-5"

client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY, max_retries=2)


def cached_system(text: str) -> list[dict]:
    """Wrap a stable system prompt with an ephemeral cache breakpoint."""
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def call_structured_tool(
    *,
    system_prompt: str,
    user_content: str,
    tool: dict,
    effort: str = "medium",
    max_tokens: int = 4096,
) -> dict:
    """Force Claude to call the given strict-schema tool and return its parsed input.

    Never uses tool_choice="auto" — the API guarantee here is that stop_reason is
    always "tool_use" and content[0].input always matches `tool`'s input_schema.
    """
    response = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=cached_system(system_prompt),
        tools=[tool],
        tool_choice={"type": "tool", "name": tool["name"]},
        output_config={"effort": effort},
        messages=[{"role": "user", "content": user_content}],
    )
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise RuntimeError(f"Expected a tool_use block from {tool['name']}, got: {response.content}")


def call_text(
    *,
    system_prompt: str,
    user_content: str,
    effort: str = "medium",
    max_tokens: int = 2048,
) -> str:
    """Plain conversational / narrative generation call — no tool forced."""
    response = client.messages.create(
        model=MODEL,
        max_tokens=max_tokens,
        system=cached_system(system_prompt),
        output_config={"effort": effort},
        messages=[{"role": "user", "content": user_content}],
    )
    text_parts = [block.text for block in response.content if block.type == "text"]
    return "".join(text_parts).strip()
