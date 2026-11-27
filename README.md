# SMARTMEET — Decoupled Architecture

AI-powered meeting assistant — Next.js frontend on Netlify + FastAPI backend.

```
smartmeet-refactored/
├── backend/                   # Python FastAPI backend
│   ├── main.py                # FastAPI app entrypoint
│   ├── api/
│   │   ├── __init__.py
│   │   ├── deps.py            # JWT auth dependency
│   │   ├── auth_router.py     # POST /auth/register, /auth/token, GET /auth/me
│   │   ├── dashboard_router.py# GET /dashboard
│   │   ├── meetings_router.py # meetings CRUD + upload/analyze/save/exports
│   │   ├── tasks_router.py    # tasks CRUD + Trello/ICS/notify
│   │   ├── settings_router.py # integrations config per user
│   │   └── integrations_router.py  # POST /integrations/seed-demo
│   ├── analyze.py             # AI analysis (Groq + heuristic fallback) ← unchanged
│   ├── transcribe.py          # STT (Groq Whisper / local fallback) ← unchanged
│   ├── auth.py                # bcrypt auth ← unchanged
│   ├── config.py              # env config ← unchanged
│   ├── db.py                  # SQLAlchemy models ← unchanged
│   ├── integrations.py        # Trello/ICS/SMTP/Slack ← unchanged
│   ├── samples/               # team_standup.txt, sprint_retro.txt
│   ├── scripts/               # seed_demo.py, make_demo_audio.py, smoke_ui.py
│   ├── tests/                 # test_core.py (21 unit tests)
│   ├── requirements.txt       # FastAPI + all original deps (no streamlit)
│   ├── Dockerfile             # uvicorn on port 8000
│   └── .env.example
│
├── frontend/                  # Next.js 14 App Router + TypeScript + Tailwind
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx     # Root layout (sidebar + providers)
│   │   │   ├── page.tsx       # Redirect → /dashboard
│   │   │   ├── login/page.tsx # Login + Register
│   │   │   ├── dashboard/page.tsx
│   │   │   ├── upload/page.tsx  # 3-stage wizard
│   │   │   ├── meetings/page.tsx
│   │   │   ├── tasks/page.tsx
│   │   │   └── settings/page.tsx
│   │   ├── components/
│   │   │   ├── Sidebar.tsx
│   │   │   ├── Providers.tsx
│   │   │   └── ui/            # StatusBadge, Chip
│   │   └── lib/
│   │       ├── api.ts         # Typed Axios API client
│   │       └── auth.tsx       # AuthContext + useAuth hook
│   ├── public/_redirects
│   ├── package.json
│   ├── next.config.ts         # output: "export" for Netlify
│   ├── tailwind.config.mjs
│   ├── tsconfig.json
│   └── .env.example
│
├── netlify/
│   └── functions/
│       └── proxy.ts           # HTTP proxy → BACKEND_API_URL (keeps host secret)
│
├── netlify.toml               # Build + redirect config
├── package.json               # Netlify Functions deps
├── tsconfig.functions.json
└── NETLIFY_DEPLOYMENT.md      # Step-by-step deployment guide
```

## Quick start

See **[NETLIFY_DEPLOYMENT.md](NETLIFY_DEPLOYMENT.md)** for full deployment instructions.

```bash
# Backend
cd backend && pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# Frontend
cd frontend && npm install && npm run dev
```
