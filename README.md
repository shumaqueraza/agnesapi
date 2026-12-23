# 🚀 Agnes → OpenAI Proxy (The "No-Code" AI Gateway)

> **"What if I told you... you can connect *any* OpenAI client to the Agnes super-agent, and not write a single line of SDK glue code?"**
> — *Some anonymous Dev, probably you, right now.*

## ⚠️ MANDATORY DISCLAIMER (READ THIS FIRST)
**THIS PROJECT IS FOR EDUCATIONAL PURPOSES ONLY.**
It reverse-engineers an unofficial, private API (`api.agnes-ai.com`) for learning purposes.
* **Do NOT** use this to resell access, bypass rate limits, or interact with the service in a way that violates its Terms of Service.
* **Do NOT** commit your personal JWT (`AGNES_TOKEN`) to GitHub. Use environment variables or secrets.
* **At your own risk.** The Agnes API may change, break, or restrict this endpoint without notice. Sapiens AI is not liable for your token leakage, credit drain, or existential dread. **Do not sue us. Pls.**

## 🎯 What It Does
It spins up a **Vercel-hosted Python service** that speaks fluent **OpenAI Protocol** on the outside, but silently dials into the **Agnes chat API** on the inside.

**You pass:** `Authorization: Bearer <YOUR_AGNES_JWT>`
**You get:** `POST /v1/chat/completions` responses that look *exactly* like `openai` Python SDK outputs.

**Yes, it supports streaming.** (SSE, the good stuff).

## 🛠️ The Tech Stack
* **FastAPI + Uvicorn:** Because Django is for people who like paperwork.
* **Requests:** For the HTTP/2 and SSE streaming magic.
* **Vercel:** Because "where do I host this?" → `vercel deploy`. Done.

## 🚀 Quick Start (The "Fun" Way)

### 1. Get Your Token (Do This Carefully)
1. Log in to `https://app.agnes-ai.com/`.
2. Open DevTools → Network → Find the `token` cookie (or check the `Authorization` header in any request).
3. **Copy the JWT.** This is your **`AGNES_TOKEN`**.
4. **Paste it nowhere public.** Keep it in your `.env` or environment.

### 2. Deploy to Vercel (2 minutes)
```bash
# Clone or use GitHub Web IDE
git clone https://github.com/YOUR_USER/agnes-openai-proxy
cd agnes-openai-proxy

# Install deps
pip install -r requirements.txt

# Run locally (dev mode)
uvicorn app:app --reload
# Go to http://127.0.0.1:8000/v1/models to test

# Deploy to Vercel (replace with your own env vars/secret if needed)
npx vercel