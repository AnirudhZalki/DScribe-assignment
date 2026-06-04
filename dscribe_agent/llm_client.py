"""
llm_client.py
Thin wrapper around Groq API with retry logic.
"""
import json
import time
import urllib.request
import urllib.error
import config

def chat(messages: list, tools: list = None, max_retries: int = 15) -> dict:
    """
    Send messages to Groq LLM.
    Returns: {"content": str, "tool_calls": [...], "error": None | str}
    """
    if not config.GROQ_API_KEY:
        return {
            "content": "[NO_API_KEY] Set GROQ_API_KEY in .env",
            "tool_calls": [],
            "error": "missing_api_key"
        }

    url = "https://api.groq.com/openai/v1/chat/completions"
    
    # Format tools for OpenAI/Groq API
    groq_tools = None
    if tools:
        groq_tools = []
        for tool in tools:
            func = tool.get("function", {})
            groq_tools.append({
                "type": "function",
                "function": {
                    "name": func.get("name"),
                    "description": func.get("description"),
                    "parameters": func.get("parameters")
                }
            })

    data = {
        "model": config.LLM_MODEL,
        "messages": messages,
        "temperature": 0.0,
    }
    
    if groq_tools:
        data["tools"] = groq_tools
        data["tool_choice"] = "auto"

    headers = {
        "Authorization": f"Bearer {config.GROQ_API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Groq-Python/0.4.2"
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(data).encode("utf-8"),
        headers=headers,
        method="POST"
    )

    for attempt in range(1, max_retries + 1):
        try:
            with urllib.request.urlopen(req) as response:
                result = json.loads(response.read().decode("utf-8"))
                
                choice = result["choices"][0]["message"]
                content = choice.get("content") or ""
                
                tool_calls_out = []
                if "tool_calls" in choice and choice["tool_calls"]:
                    for tc in choice["tool_calls"]:
                        if tc["type"] == "function":
                            func_call = tc["function"]
                            args_str = func_call.get("arguments", "{}")
                            try:
                                args = json.loads(args_str)
                            except:
                                args = {}
                                
                            tool_calls_out.append({
                                "id": tc.get("id", f"call_{attempt}"),
                                "name": func_call["name"],
                                "arguments": args
                            })
                            
                return {"content": content, "tool_calls": tool_calls_out, "error": None}

        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            err_msg = f"HTTP {e.code}: {err_body}"
            
            # Auth errors -> Never retry
            if e.code in (401, 403):
                return {"content": None, "tool_calls": [], "error": f"Auth Error: {err_msg}"}
                
            # Rate limit or server error
            if e.code in (429, 500, 502, 503, 504):
                print(f"\n[LLM] Groq limit or busy (attempt {attempt}). Retrying in {attempt*3}s...")
                time.sleep(attempt * 3)
                continue
                
            if attempt < max_retries:
                time.sleep(attempt)
            else:
                return {"content": None, "tool_calls": [], "error": err_msg}
                
        except Exception as exc:
            err = str(exc)
            if attempt < max_retries:
                time.sleep(attempt)
            else:
                return {"content": None, "tool_calls": [], "error": err}

    return {"content": None, "tool_calls": [], "error": "max retries exceeded"}
