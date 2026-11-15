import json
import os
import httpx

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

def tool(name: str, description: str, properties: dict | None = None) -> dict:
    """Build an OpenAI-format tool definition."""
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties or {},
                "required": list(properties or {}),
            },
        },
    }

TOOLS = [
    tool("play", "Play a song or artist", {"query": {"type": "string"}}),
    tool("pause", "Pause playback"),
    tool("next_track", "Skip to next track"),
    tool("previous_track", "Go to previous track"),
    tool("favorite", "Add current track to favorites"),
    tool("unfavorite", "Remove current track from favorites"),
    tool("toggle_record", "Start or stop voice recording"),
    tool("set_mood", "Change the app mood",
         {"mood_id": {"type": "string", "enum": ["chill", "party", "focus", "dark"]}}),
    tool("generate_playlist", "Create a playlist from a description",
         {"prompt": {"type": "string"}}),
]

SYSTEM = (
    "You control a music app by voice. The user may speak any language. "
    "Text comes from speech recognition in 3-second chunks, so words may be cut "
    "or misheard (e.g. 'следовать' may mean 'следующую'). "
    "Call the tools that fulfil the request. If nothing is clearly requested, call no tools."
)

MAX_STEPS = 5


async def ask_llm(client: httpx.AsyncClient, messages: list[dict]) -> dict:
    """Send the conversation to the LLM and return its reply message."""
    response = await client.post(
        "https://openrouter.ai/api/v1/chat/completions",
        headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
        json={"model": "openai/gpt-oss-120b", "messages": messages, "tools": TOOLS},
    )
    return response.json()["choices"][0]["message"]


async def run_agent(text: str) -> list[dict]:
    """Return the list of actions the LLM chose for a voice phrase.

    The model often emits one tool call per reply, so we confirm each call
    and ask again until it stops calling tools.
    """
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": text},
    ]
    actions = []
    async with httpx.AsyncClient(timeout=30) as client:
        for _ in range(MAX_STEPS):
            message = await ask_llm(client, messages)
            calls = message.get("tool_calls") or []
            if not calls:
                break
            messages.append(message)
            for call in calls:
                actions.append({
                    "name": call["function"]["name"],
                    "args": json.loads(call["function"]["arguments"] or "{}"),
                })
                messages.append({"role": "tool", "tool_call_id": call["id"], "content": "done"})
    return actions