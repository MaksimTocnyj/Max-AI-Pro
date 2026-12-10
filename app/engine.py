import json
import httpx
from . import config, store, mcp_client, model_registry

MAX_TOOL_ROUNDS = 4


def _openai_tools(mcp_tools):
    return [{
        "type": "function",
        "function": {
            "name": f"mcp__{item['server']}__{item['name']}",
            "description": (item["description"] or "MCP tool")[:1000],
            "parameters": item["inputSchema"],
        },
    } for item in mcp_tools]


async def reply(client_id, user_id, message, model_id=None):
    profile = model_registry.get_model(model_id)
    history = store.history(client_id, user_id)
    messages = [
        {"role": "system", "content": config.SYSTEM_PROMPT + "\n" + profile["system_prompt"] + (
            "\nТы можешь использовать подключённые MCP-инструменты. "
            "Вызывай инструменты только когда это помогает запросу. "
            "Инструменты, не помеченные readOnly, не выполняй: объясни пользователю, "
            "что для действия требуется отдельное подтверждение."
        )},
        *history,
        {"role": "user", "content": message},
    ]
    headers = {"Authorization": f"Bearer {config.MODEL_API_KEY}"} if config.MODEL_API_KEY else {}
    tools, _ = await mcp_client.list_tools()
    tool_map = {f"mcp__{t['server']}__{t['name']}": t for t in tools}
    payload = {"model": profile["model"], "messages": messages, "temperature": profile["temperature"]}
    if tools:
        payload["tools"] = _openai_tools(tools)
        payload["tool_choice"] = "auto"

    async with httpx.AsyncClient(timeout=180) as client:
        for _ in range(MAX_TOOL_ROUNDS + 1):
            response = await client.post(
                config.MODEL_BASE_URL.rstrip("/") + "/chat/completions",
                headers=headers, json=payload,
            )
            response.raise_for_status()
            choice = response.json()["choices"][0]
            assistant = choice["message"]
            if not assistant.get("tool_calls"):
                answer = (assistant.get("content") or "").strip()
                store.save(client_id, user_id, "user", message)
                store.save(client_id, user_id, "assistant", answer)
                return answer
            messages.append(assistant)
            for call in assistant["tool_calls"]:
                name = call["function"]["name"]
                item = tool_map.get(name)
                if not item:
                    result = {"error": "Unknown MCP tool"}
                elif not item["readOnly"]:
                    result = {"error": "This MCP action is not marked read-only. Ask the user for explicit confirmation before executing it."}
                else:
                    try:
                        args = json.loads(call["function"].get("arguments") or "{}")
                        result = await mcp_client.call_tool(item["server"], item["name"], args)
                    except Exception as exc:
                        result = {"error": str(exc)[:500]}
                messages.append({
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result, ensure_ascii=False, default=str)[:12000],
                })
    raise RuntimeError("Maximum MCP tool-call rounds exceeded")
