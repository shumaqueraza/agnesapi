# 🚀 Agnes → OpenAI Proxy (The "No-Code" AI Gateway)

> **"What if I told you... you can connect *any* OpenAI client to the Agnes super-agent, and not write a single line of SDK glue code?"**
>—  *Some anonymous Developer*

## ⚠️ MANDATORY DISCLAIMER (READ THIS FIRST)
**THIS PROJECT IS FOR EDUCATIONAL PURPOSES ONLY.**
It reverse-engineers an unofficial, private API (`api.agnes-ai.com`) for learning purposes.
* **Do NOT** use this to resell access, bypass rate limits, or interact with the service in a way that violates its Terms of Service.
* **Do NOT** commit your personal JWT (`AGNES_TOKEN`) to GitHub. Use environment variables or secrets.
* **At your own risk.** The Agnes API may change, break, or restrict this endpoint without notice. Sapiens AI is not liable for your token leakage, credit drain, or existential dread. **Do not sue me. Pls.**

## 🎯 What It Does
It spins up a **Vercel-hosted Python service** that speaks fluent **OpenAI Protocol** on the outside, but silently dials into the **Agnes chat API** on the inside.

**You pass:** `Authorization: Bearer <YOUR_AGNES_JWT>`
**You get:** `POST /v1/chat/completions` responses that look *exactly* like `openai` Python SDK outputs.

**Yes, it supports streaming.** (SSE, the good stuff).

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

Or with curl:
```bash
curl https://agnes.smqdev.xyz/v1/chat/completions \
  -H "Authorization: Bearer $AGNES_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"model":"super","stream":false,"messages":[{"role":"user","content":"hi"}]}'
```

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/v1/chat/completions` | OpenAI-compatible chat (stream or not) |
| `GET` | `/v1/models` | Health check + model list |
| `GET` | `/` | Landing page (if `public/index.html` exists in repo) |

**Request body** (`/v1/chat/completions`):
```json
{
  "model": "super",
  "messages": [{"role": "user", "content": "hello"}],
  "stream": true
}
```
- `model` maps to Agnes' `agent_type` (default `"super"`)
- `stream: true` → SSE chunks, `stream: false` → single JSON body

## 🔐 Security Notes
- Your JWT is sent **per-request** by the client, the server never stores it.
- **Rotate tokens** if you've ever pasted one into a chat, forum, or repo (logging -> login again may do it idk (not tested) ).
- Add tokens to `.gitignore` via env-var loading. Never hardcode.

## 📁 Project Structure
```
agnesapi/
├── app.py              # FastAPI app (API + landing page route)
├── public/
│   └── index.html      # Fun landing page served at `/`
├── vercel.json         # Vercel build + routes config
├── requirements.txt    # fastapi, uvicorn, requests
├── .gitignore
└── README.md
```

## 🧪 Troubleshooting
| Symptom | Fix |
|---|---|
| `401` from Agnes | Your JWT is expired/invalid, grab a fresh one from `app.agnes-ai.com` |
| `502` from this proxy | Agnes returned an error code, check `error.message` in the response body |
| Streaming hangs | Vercel's serverless timeout (~60s default on hobby), keep responses short or upgrade |
| Domain shows "Invalid" in Vercel | DNS CNAME not propagated yet, wait 5–15 min, then click Retry |

---
**Made with ☕ and a not so questionable amount of reverse-engineering. No lawyers were consulted. Do not sue. Pls.**
