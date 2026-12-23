"""
OpenAI-compatible wrapper around the Agnes chat API.
Depends on: requests (pip install requests)
Run:        uvicorn app:app            (dev)
Deploy:     Vercel, Python runtime, streaming enabled (see vercel.json)
"""
import json, time, uuid
import requests
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse, HTMLResponse

BASE = "https://api.agnes-ai.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"

def auth_headers(token):
    token = token.strip()
    return {
        "Authorization": f"Bearer {token}" if not token.lower().startswith("bearer ") else token,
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
    h = h.strip()
    if h and h[:1] == "{" and h.strip().endswith("}"):   # mehh ignore this bs
        try:
            h = json.loads(h).get("token") or ""
        except Exception:
            pass
    if not h:
        raise HTTPException(401, "Missing auth: send `Authorization: Bearer <Agnes JWT>`")
    return h

def agnes_post(path, token, payload):
    r = requests.post(BASE + path, headers=auth_headers(token), json=payload, timeout=60)
    r.raise_for_status()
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
        headers={**auth_headers(token), "Accept": "text/event-stream"},
        json=body, stream=True, timeout=120,
    ) as r:
        r.raise_for_status()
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
            if ev.get("event") == "MessageDelta":
                yield ev.get("data", {}).get("content") or ""

app = FastAPI()

@app.get("/")
def landing():
    with open("public/index.html") as f:
        return HTMLResponse(f.read())

@app.get("/v1/models")
def models(req: Request):
    get_token(req)  # checking if this really u 🤨
    return {"object": "list", "data": [
        {"id": "agnes", "object": "model", "created": int(time.time()), "owned_by": "agnes-ai"}
    ]}

@app.post("/v1/chat/completions")
async def chat_completions(req: Request):
    token = get_token(req)
    body = await req.json()
    messages = body.get("messages") or []
    user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
    agent_type = body.get("model") or "super"      # use `model` to pick the SUPAH DUPAH agent (it costs credit <3)
    do_stream = body.get("stream") is True
    cid = uuid.uuid4().hex

    def sse(chunk_json):
        return f"data: {chunk_json}\n\n"
#why r u even checking the comments?
    if do_stream:
        def gen():
            base = {"id": cid, "object": "chat.completion.chunk", "created": int(time.time()), "model": agent_type}
            try:
                conv_id, extra = create_conversation(token, (user[:40] or "chat"))
            except Exception as e:
                yield sse({"error": str(e)})
                yield "data: [DONE]\n\n"
                return
            role_chunk = {**base, "choices": [{"index": 0, "delta": {"role": "assistant"}, "finish_reason": None}]}
            yield sse(json.dumps(role_chunk))
            full = []
            for part in stream_agnes(token, conv_id, user, extra, agent_type):
                full.append(part)
                delta = {**base, "choices": [{"index": 0, "delta": {"content": part}, "finish_reason": None}]}
                yield sse(json.dumps(delta))
            end = {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
            yield sse(json.dumps(end))
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    # mehh dump everything
    conv_id, extra = create_conversation(token, (user[:40] or "chat"))
    text = "".join(list(stream_agnes(token, conv_id, user, extra, agent_type)))
    return {
        "id": cid, "object": "chat.completion", "created": int(time.time()),
        "model": agent_type,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": len(user) // 4, "completion_tokens": len(text) // 4, "total_tokens": (len(user)+len(text)) // 4},
    }