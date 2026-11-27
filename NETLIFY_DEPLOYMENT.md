# SMARTMEET — Netlify + FastAPI Deployment Guide

## Architecture Overview

```
Browser → Netlify CDN (Next.js static export)
           ↓ /api/* requests
        Netlify Function (proxy.ts) — keeps BACKEND_API_URL secret
           ↓ forwards to
        Python FastAPI backend (Render / Railway / Fly.io / Docker)
           ↓
        SQLite + uploads/cache volume
```

---

## Step 1 — Deploy the Python Backend

The backend is a standalone FastAPI service. Deploy it on **Render**, **Railway**, **Fly.io**, or any Docker host.

### Option A — Render (recommended, free tier available)

1. Create a new **Web Service** on [render.com](https://render.com).
2. Connect your GitHub repo; set **Root Directory** to `backend/`.
3. Set **Build Command**: `pip install -r requirements.txt`
4. Set **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Add a **Persistent Disk** (or use Render's disk) mounted at `/app/data` for SQLite + uploads.
6. Set **Environment Variables** (copy from `backend/.env.example`):

| Variable | Value |
|----------|-------|
| `SECRET_KEY` | `openssl rand -hex 32` output |
| `GROQ_API_KEY` | Your GroqCloud key (free: https://console.groq.com) |
| `GROQ_MODEL` | `openai/gpt-oss-120b` |
| `ALLOWED_ORIGINS` | Your Netlify site URL, e.g. `https://smartmeet.netlify.app` |
| `MAX_UPLOAD_MB` | `200` |

7. Note your backend URL, e.g. `https://smartmeet-api.onrender.com`.

### Option B — Docker (Fly.io / Railway / VPS)

```bash
cd backend
docker build -t smartmeet-api .
# Fly.io
fly launch --dockerfile Dockerfile --name smartmeet-api
fly volumes create smartmeet_data --size 5
# set secrets
fly secrets set SECRET_KEY=... GROQ_API_KEY=... ALLOWED_ORIGINS=https://smartmeet.netlify.app
fly deploy
```

### Option C — docker-compose (self-hosted VPS)

```yaml
# docker-compose.yml (backend only)
services:
  api:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: ./backend/.env
    volumes:
      - smartmeet_data:/app/data
    restart: unless-stopped
volumes:
  smartmeet_data:
```

---

## Step 2 — Seed the Demo User (optional)

SSH into the backend container and run:

```bash
cd /app
python scripts/seed_demo.py
# → Demo account: demo / demo1234
```

---

## Step 3 — Deploy the Frontend to Netlify

### Option A — Netlify CLI

```bash
npm install -g netlify-cli
cd smartmeet-refactored    # repo root
netlify init               # or netlify link
netlify env:set BACKEND_API_URL https://smartmeet-api.onrender.com
netlify deploy --prod
```

### Option B — Netlify Dashboard (Git integration)

1. Push this repo to GitHub/GitLab.
2. **New site → Import from Git** in Netlify.
3. Set **Base directory** to `frontend/`, **Build command** to `npm run build`, **Publish directory** to `frontend/out`.
4. Under **Site configuration → Environment variables**, add:

| Variable | Value | Notes |
|----------|-------|-------|
| `BACKEND_API_URL` | `https://smartmeet-ejow.onrender.com` | Used by Netlify serverless proxy |
| `NEXT_PUBLIC_API_BASE` | `/api` *(or `https://smartmeet-ejow.onrender.com/api`)* | Use direct Render URL if uploading audio > 6 MB or for files needing >10s processing |

5. Deploy!

Netlify Functions (`netlify/functions/proxy.ts`) are auto-deployed alongside the frontend.

---

## Step 4 — Verify

1. Open your Netlify URL → you should see the SMARTMEET login page.
2. Register or log in as `demo` / `demo1234`.
3. Navigate to **New Meeting**, paste a transcript, and click **Analyze**.
4. Check **Dashboard** for metrics, **Meetings** for the saved meeting, **Tasks** for action items.

---

## Local Development

```bash
# Backend
cd backend
cp .env.example .env     # fill in GROQ_API_KEY and SECRET_KEY
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend (new terminal)
cd frontend
cp .env.example .env.local
# NEXT_PUBLIC_API_BASE=http://localhost:8000/api  (direct — no Netlify proxy locally)
npm install
npm run dev
# → http://localhost:3000
```

> [!NOTE]
> When developing locally, set `NEXT_PUBLIC_API_BASE=http://localhost:8000/api` in `frontend/.env.local`
> so the frontend talks directly to the FastAPI server (skipping the Netlify proxy).

---

## Environment Variables Reference

### `backend/.env`

| Variable | Default | Purpose |
|----------|---------|---------|
| `SECRET_KEY` | — | **Required.** JWT signing key (`openssl rand -hex 32`) |
| `JWT_ALGORITHM` | `HS256` | JWT algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `10080` | Token lifetime (7 days) |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | CORS origins (comma/space separated) |
| `GROQ_API_KEY` | — | GroqCloud key — without it, demo heuristic mode runs |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | LLM model |
| `GROQ_WHISPER_MODEL` | `whisper-large-v3-turbo` | Cloud Whisper model |
| `TRANSCRIBE_ENGINE` | `auto` | `auto` / `groq` / `local` |
| `WHISPER_MODEL` | `base` | Local Whisper model size |
| `MOCK_MODE` | `0` | `1` forces demo mode |
| `MAX_UPLOAD_MB` | `200` | Upload file size limit |
| `TRELLO_*`, `SMTP_*`, `SLACK_WEBHOOK_URL` | — | Integration defaults |

### `frontend/.env.local`

| Variable | Default | Purpose |
|----------|---------|---------|
| `NEXT_PUBLIC_API_BASE` | `/api` | API base URL for the browser client |
| `BACKEND_API_URL` | — | **Netlify Function only** — backend host (never exposed to browser) |

---

## Security Notes

- `BACKEND_API_URL` is used exclusively inside the Netlify Function (Node.js server-side) — it is **never sent to the browser**.
- JWT tokens are stored in `localStorage`. For production, consider `httpOnly` cookies.
- Integration credentials (Trello token, SMTP password, Slack webhook) are stored in SQLite as plaintext — use a secrets manager in production.
- Always use HTTPS in production.
- Never commit `.env` or `.env.local`.
