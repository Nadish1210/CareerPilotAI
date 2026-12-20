# CareerPilot AI — Streamlit Cloud Edition

Yeh project ab **Vercel + Render** ke bajaye seedha **Streamlit Community Cloud** par 1 hi repo se deploy hone ke liye tayyar hai.

## What's Included
- `app.py` — Complete Streamlit UI (Login/Signup, Dashboard, My CVs, Live CV Builder with 6 Templates, PDF/DOCX Export, PDF/DOCX Import, AI Career Assistant, Profile, and Admin Console).
- `core/` — Reused backend modules (no FastAPI/Render needed):
  - `config.py` (reads Streamlit Secrets first, then env vars)
  - `db.py` (Supabase PostgreSQL/Storage + automatic **In-Memory Demo Mode** fallback)
  - `security.py` (bcrypt password hashing + Fernet encryption)
  - `cv_export.py` (ReportLab PDF + python-docx DOCX export)
  - `cv_parser.py` (PDF/DOCX text extractor + heuristic fallback)
  - `ai_service.py` (Gemini AI chat with function calling + JSON parser)
  - `preview.py` (Live HTML A4 CV preview)
- `.streamlit/config.toml` — Emerald light theme & server settings
- `.streamlit/secrets.toml.example` — Ready-to-paste Secrets template
- `requirements.txt` — Minimal dependencies for Streamlit Cloud
- `database/migrations/` — Original Supabase SQL migrations (reference)

## How to Deploy on Streamlit Community Cloud
1. **GitHub repo banayein** aur is folder ki saari files push kar dein (make sure `.streamlit/secrets.toml` GitHub par push na ho — `.gitignore` already isse block karta hai).
2. **[share.streamlit.io](https://share.streamlit.io)** par jayein → **Create app** → apna GitHub repo select karein:
   - **Branch:** `main`
   - **Main file path:** `app.py`
3. **Advanced settings → Secrets** mein `.streamlit/secrets.toml.example` wala template paste karein aur apni keys daalein:
   - **Supabase Persistent DB (recommended):** `SUPABASE_SERVICE_ROLE_KEY` set karein.
   - **Instant Demo Mode (bina Supabase key ke):** `SUPABASE_SERVICE_ROLE_KEY` khali chhor dein — app automatically in-memory DB + default Admin (`admin` / `Admin@12345`) aur sample CV ke saath chal padegi.
   - **Gemini AI:** `GEMINI_API_KEY` set karein (ya login kar ke **Admin → AI Settings** mein save karein).
4. **Deploy!** click karein — 2–3 minutes mein live URL mil jayega.

## Local Run
```bash
pip install -r requirements.txt
streamlit run app.py
```

Developed by Nadish.
