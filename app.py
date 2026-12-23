"""
OpenAI-compatible wrapper around the Agnes chat API.
Depends on: requests (pip install requests)
Run:        uvicorn app:app            (dev)
Deploy:     Vercel, Python runtime, streaming enabled (see vercel.json)

Multi-turn: Agnes holds history server-side per conversation_id.
The response id is the real Agnes conversation id. Pass it back via
x-agnes-conversation-id (or OpenAI SDK extra_headers) on the next turn.
Omit it or send "new" to start a fresh conversation.
"""
import json
import time

import requests
from fastapi import Body, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, StreamingResponse

BASE = "https://api.agnes-ai.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:162.0) Gecko/20100101 Firefox/162.0"

# Verified from the official web app HAR. No upstream models list exists.
AGENT_TYPES = ["super"]


def auth_headers(token):
    token = token.strip()
    return {
        "Authorization": token if token.lower().startswith("bearer ") else f"Bearer {token}",
        "Content-Type": "application/json",
        "User-Agent": UA,
        "Referer": "https://app.agnes-ai.com/",
        "Origin": "https://app.agnes-ai.com",
        "X-User-Language": "en",
        "X-Platform": "1",
        "X-App-Timezone": "Asia/Kolkata",
        "X-Client-Time-Ms": str(int(time.time() * 1000)),
    }


def get_token(req: Request) -> str:
    h = req.headers.get("Authorization", "").strip()
    if h.lower().startswith("bearer "):
        h = h[7:].strip()
    if h.startswith("{") and h.endswith("}"):
        try:
            h = json.loads(h).get("token") or ""
        except Exception:
            pass
    if not h:
        raise HTTPException(401, "Missing auth: send `Authorization: Bearer <Agnes JWT>`")
    return h


def agnes_post(path, token, payload):
    try:
        r = requests.post(BASE + path, headers=auth_headers(token), json=payload, timeout=60)
    except requests.RequestException as e:
        raise HTTPException(502, f"Agnes unreachable: {e}")
    if r.status_code in (401, 403):
        raise HTTPException(401, "Agnes rejected the JWT; sign in again for a fresh token")
    if r.status_code >= 400:
        raise HTTPException(502, f"Agnes HTTP {r.status_code}: {r.text[:300]}")
    j = r.json()
    if j.get("code") not in ("000000", None):
        raise HTTPException(502, f"Agnes error {j.get('code')}: {j.get('message')}")
    return j.get("data") or {}


def create_conversation(token, title):
    d = agnes_post("/api/v1/agnes/conversation", token, {"title": title})
    return d["conversation_id"], d.get("extra_context") or {}


def stream_agnes(token, conversation_id, query, extra_context, agent_type="super"):
    body = {
        "conversation_id": conversation_id,
        "query": query,
        "agent_type": agent_type,
        "files": [],
        "extra_context": extra_context or {"milestone": {}, "agent_params": {}},
        "chat_mode": "quick",
    }
    with requests.post(
        BASE + "/api/v1/agnes/chat/stream",
        headers={**auth_headers(token), "Accept": "text/event-stream", "Cache-Control": "no-cache"},
        json=body,
        stream=True,
        timeout=120,
    ) as r:
        if r.status_code in (401, 403):
            raise HTTPException(401, "Agnes rejected the JWT; sign in again for a fresh token")
        if r.status_code >= 400:
            raise HTTPException(502, f"Agnes HTTP {r.status_code}: {r.text[:300]}")
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data:"):
                continue
            payload = line[5:].strip()
            if not payload:
                continue
            try:
                ev = json.loads(payload)
            except json.JSONDecodeError:
                continue
            # Agnes sends both `event: MessageDelta` and `"type": "MessageDelta"` in the JSON.
            if ev.get("type") == "MessageDelta":
                yield ev.get("data", {}).get("content") or ""


def last_user_message(messages):
    for m in reversed(messages or []):
        if isinstance(m, dict) and m.get("role") == "user":
            content = m.get("content", "")
            return content if isinstance(content, str) else ""
    return ""


def resolve_conversation(req, token, user):
    cid = req.headers.get("x-agnes-conversation-id", "").strip()
    if cid and cid.lower() != "new":
        # Serverless has no shared state, so start subsequent turns with empty extra_context.
        # Verified live: Agnes still keeps the conversation history by conversation_id.
        return cid, {"milestone": {}, "agent_params": {}}
    return create_conversation(token, (user[:40] or "chat"))


app = FastAPI()


@app.get("/")
def landing():
    try:
        with open("public/index.html", encoding="utf-8") as f:
            return HTMLResponse(f.read())
    except FileNotFoundError:
        return HTMLResponse("<h1>Agnes OpenAI Proxy</h1><p>API at /v1</p>")


@app.get("/v1/models")
def models(req: Request):
    get_token(req)  # header presence only; does not validate the JWT with Agnes
    return {
        "object": "list",
        "data": [
            {"id": a, "object": "model", "created": int(time.time()), "owned_by": "agnes-ai"}
            for a in AGENT_TYPES
        ],
    }


@app.post("/v1/chat/completions")
def chat_completions(req: Request, body: dict = Body(...)):
    # Sync def: FastAPI runs this in a threadpool, so blocking requests do not stall the loop.
    token = get_token(req)
    user = last_user_message(body.get("messages"))
    if not user:
        raise HTTPException(400, "No user message found in `messages`")

    agent_type = body.get("model") or AGENT_TYPES[0]
    if agent_type == "agnes":  # compat with the old placeholder id
        agent_type = AGENT_TYPES[0]
    do_stream = body.get("stream") is True

    conv_id, extra = resolve_conversation(req, token, user)
    created = int(time.time())

    def sse(obj):
        return f"data: {json.dumps(obj)}\n\n"

    if do_stream:
        def gen():
            base = {
                "id": conv_id,
                "object": "chat.completion.chunk",
                "created": created,
                "model": agent_type,
            }
            yield sse({**base, "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]})
            try:
                for part in stream_agnes(token, conv_id, user, extra, agent_type):
                    yield sse({**base, "choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}]})
            except (HTTPException, requests.RequestException) as e:
                detail = e.detail if isinstance(e, HTTPException) else str(e)
                yield sse({"error": detail})
            yield sse({**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]})
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    try:
        text = "".join(stream_agnes(token, conv_id, user, extra, agent_type))
    except (HTTPException, requests.RequestException):
        raise
    # Agnes does not report token counts. Zero keeps the OpenAI shape without inventing numbers.
    return {
        "id": conv_id,
        "object": "chat.completion",
        "created": created,
        "model": agent_type,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
    }
