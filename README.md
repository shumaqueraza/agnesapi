# 🚀 Agnes → OpenAI Proxy (The "No-Code" AI Gateway)

> **"What if I told you... you can connect *any* OpenAI client to the Agnes super-agent, and not write a single line of SDK glue code?"**  
> *Some anonymous Developer*

## ⚠️ MANDATORY DISCLAIMER (READ THIS FIRST)

**THIS PROJECT IS FOR EDUCATIONAL PURPOSES ONLY.** It reverse-engineers an unofficial, private API (`api.agnes-ai.com`) for learning purposes.

* **Do NOT** use this to resell access, bypass rate limits, or interact with the service in a way that violates its Terms of Service.
* **Do NOT** commit your personal JWT (`AGNES_TOKEN`) to GitHub. Use environment variables or secrets.
* **At your own risk.** The Agnes API may change, break, or restrict this endpoint without notice. Sapiens AI is not liable for your token leakage, credit drain, or existential dread. **Do not sue me. Pls.**

## 🔐 JWT Security Warning

Your Agnes JWT is a **session credential**, essentially your password for `app.agnes-ai.com`.

* **Never** share it, commit it, hardcode it, or put it in frontend or browser code.
* Passing it as an OpenAI client's `api_key` sends it to that client and to whatever host runs the bridge. Only use a client and deployment you trust.
* Keep it in an environment variable (`.env`, already gitignored), and **rotate it immediately** if it ever appears in a chat, forum, HAR file, or repo.

## 🎯 What It Does

A small **Vercel-hosted Python service** that speaks **OpenAI Protocol** on the outside and dials into the **Agnes chat API** on the inside.

**You pass:** `Authorization: Bearer <YOUR_AGNES_JWT>`  
**You get:** `POST /v1/chat/completions` responses shaped like `openai` Python SDK outputs, buffered or streamed over SSE.

**Multi-turn works.** The response `id` is the real Agnes `conversation_id`. Pass it back via `x-agnes-conversation-id` (or OpenAI SDK `extra_headers`) on the next turn and Agnes keeps the conversation server-side. Omit it or send `new` to start a fresh conversation.

## 🌐 Live Endpoints

| Domain | Notes |
|---|---|
| `https://agnes.smqdev.xyz/v1` | Custom domain (primary) |
| `https://agnesapi.vercel.app/v1` | Vercel subdomain (fallback) |

Both serve the same app, no code differences. Hit either.

## 🛠️ The Tech Stack

* **FastAPI + Uvicorn:** Because Django is for people who like paperwork.
* **Requests:** For the HTTP/SSE streaming magic.
* **Vercel:** Because "where do I host this?" → `vercel deploy`. Done.

## 🚀 Quick Start (The "Fun" Way)

### 1. Get Your Token (Do This Carefully)

1. Log in to `https://app.agnes-ai.com/`.
2. Open DevTools → Application → Cookies → grab the `token` value (or check the `Authorization` header in any network request).
3. **Copy the JWT.** This is your **`AGNES_TOKEN`**.
4. **Paste it nowhere public.** Keep it in a `.env` file or environment variable.

### 2. Run Locally

```bash
git clone https://github.com/shumaqueraza/agnesapi
cd agnesapi

pip install -r requirements.txt
uvicorn app:app --reload

# smoke test
curl http://127.0.0.1:8000/v1/models -H "Authorization: Bearer $AGNES_TOKEN"
```

### 3. Deploy to Vercel

```bash
npx vercel
```

### 4. Call It Like OpenAI

```python
from openai import OpenAI

client = OpenAI(
    base_url="https://agnes.smqdev.xyz/v1",   # or https://agnesapi.vercel.app/v1
    api_key="<your Agnes JWT>",
)

resp = client.chat.completions.create(
    model="super",
    messages=[{"role": "user", "content": "explain tung tung tung sahur"}],
    stream=True,
)
for ev in resp:
    print(ev.choices[0].delta.content or "", end="")
```

One call in a loop, with conversation memory:

```python
conv_id = None
while True:
    prompt = input("you: ")
    if prompt.lower() in ("quit", "exit"):
        break

    # First turn: no header. Later turns: reuse the real Agnes conversation id.
    headers = {"x-agnes-conversation-id": conv_id} if conv_id else {}
    resp = client.chat.completions.create(
        model="super",
        messages=[{"role": "user", "content": prompt}],
        extra_headers=headers,
    )
    conv_id = resp.id
    print("agnes:", resp.choices[0].message.content)
```

Or with curl:

```bash
curl https://agnes.smqdev.xyz/v1/chat/completions \
  -H "Authorization: Bearer $AGNES_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"model":"super","stream":false,"messages":[{"role":"user","content":"hi"}]}'

# Next turn, reusing the "id" from the previous response:
curl https://agnes.smqdev.xyz/v1/chat/completions \
  -H "Authorization: Bearer $AGNES_TOKEN" \
  -H "x-agnes-conversation-id: <id-from-previous-response>" \
  -H "Content-Type: application/json" \
  -d '{"model":"super","stream":false,"messages":[{"role":"user","content":"now add osaka"}]}'
```

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/v1/chat/completions` | OpenAI-compatible chat (stream or not) |
| `GET` | `/v1/models` | Returns the verified agent list (`super`). Checks header presence only; does not validate the JWT or contact Agnes. |
| `GET` | `/` | Landing page served from `public/index.html` |

**Request body** (`/v1/chat/completions`):

| Field | Type | Default | Notes |
|---|---|---|---|
| `model` | string | `"super"` | Maps to Agnes `agent_type`. Legacy `"agnes"` aliases to `"super"`. Consumes credit. |
| `messages` | array | `[]` | Only the last `role: "user"` string message is sent upstream per call. |
| `stream` | boolean | `false` | `true` returns SSE chunks ending in `data: [DONE]`; `false` returns one JSON object. |

**Headers**:

* `Authorization: Bearer <AGNES_JWT>` (required on every route)
* `x-agnes-conversation-id: <id>` (optional; reuse a conversation, or send `new` for a fresh one)

**Responses**:

* `id` is the real Agnes `conversation_id`, not a random UUID. Reuse it on the next request for multi-turn memory.
* `usage` is always zero because Agnes does not expose token counts.
* Responses shown in the landing page and README are illustrative: `created` is the current Unix timestamp, `id` is a per-conversation numeric string, and assistant text varies.

**Streaming** (`stream: true`): emits `chat.completion.chunk` SSE events with `delta.role`, `delta.content` chunks, `finish_reason: "stop"`, and a final `data: [DONE]`. On a setup failure, emits `data: {"error": "..."}` before `[DONE]`.

## 🔐 Security Notes

* Your JWT is sent **per-request** by the client, the server never stores it.
* Rotate tokens if you have ever pasted one into a chat, forum, HAR file, or repo.
* `.env` is gitignored. Never hardcode tokens or ship them to the browser.

## 📁 Project Structure

```
agnesapi/
├── app.py              # FastAPI app (API + landing page route)
├── public/
│   ├── index.html      # Fun landing page served at `/`
│   ├── drakeMeme.png   # Meme asset used by the landing page
│   ├── samepic.png     # Meme asset used by the landing page
│   └── gru.png         # Meme asset used by the landing page
├── vercel.json         # Vercel build + routes config
├── requirements.txt    # fastapi, uvicorn, requests
├── .gitignore
├── LICENSE
└── README.md
```

## 🧪 Troubleshooting

| Symptom | Fix |
|---|---|
| `400` No user message | Include at least one `role: "user"` message with string content. |
| `401` Missing auth | Send `Authorization: Bearer <AGNES_JWT>`. |
| `401` Agnes rejected the JWT | Your token is expired or invalid. Sign in again at `app.agnes-ai.com` and grab a fresh one. |
| `502` from this proxy | Agnes is unreachable or returned an error. Read `detail` for the upstream status, code and message. |
| Streaming hangs or cuts off | Vercel's serverless timeout (~60s default on hobby), keep responses short or upgrade. |
| Domain shows "Invalid" in Vercel | DNS CNAME not propagated yet, wait 5 to 15 min, then click Retry. |

---
**Made with ☕ and a not so questionable amount of reverse-engineering. No lawyers were consulted. Do not sue. Pls.**
