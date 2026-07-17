import json
from functools import lru_cache

from openai import OpenAI

from app.config import settings

MODEL = settings.OPENAI_MODEL


@lru_cache(maxsize=1)
def get_client() -> OpenAI:
    """Lazily construct the OpenAI client on first use. The SDK validates the API key
    eagerly at construction time, so this stays lazy rather than module-level — an
    unset key should only break the LLM-calling endpoints, not stop the whole app
    (and the FastAPI worker/Celery worker processes) from starting."""
    return OpenAI(api_key=settings.OPENAI_API_KEY, max_retries=2)


def _to_openai_tool(tool: dict) -> dict:
    """Convert our provider-agnostic strict-schema tool definition (name/description/
    strict/input_schema) into OpenAI's function-calling shape."""
    return {
        "type": "function",
        "function": {
            "name": tool["name"],
            "description": tool["description"],
            "parameters": tool["input_schema"],
            "strict": tool.get("strict", True),
        },
    }


def call_structured_tool(
    *,
    system_prompt: str,
    user_content: str,
    tool: dict,
    temperature: float = 0.2,
    max_tokens: int = 4096,
) -> dict:
    """Force the model to call the given strict-schema tool and return its parsed
    arguments. Never uses tool_choice="auto" — forcing the specific function name
    guarantees a tool_calls response instead of a free-text reply, and `strict: true`
    guarantees the arguments validate exactly against the schema."""
    response = get_client().chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        tools=[_to_openai_tool(tool)],
        tool_choice={"type": "function", "function": {"name": tool["name"]}},
    )
    message = response.choices[0].message
    if not message.tool_calls:
        raise RuntimeError(f"Expected a tool call for {tool['name']}, got: {message.content}")
    return json.loads(message.tool_calls[0].function.arguments)


def call_text(
    *,
    system_prompt: str,
    user_content: str,
    temperature: float = 0.4,
    max_tokens: int = 2048,
) -> str:
    """Plain conversational / narrative generation call — no tool forced."""
    response = get_client().chat.completions.create(
        model=MODEL,
        max_tokens=max_tokens,
        temperature=temperature,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
    )
    return (response.choices[0].message.content or "").strip()
