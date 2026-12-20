# CareerPilot AI – Setup guide

## 1. Extract
Unzip `CareerPilotAI.zip`, open a terminal in the folder.

## 2. Supabase
1. Open your project (`https://fighgwrxqjvyqakkzvuj.supabase.co`) > SQL Editor.
2. Run in order: `database/migrations/001_schema.sql`, `002_rls_storage.sql`, `003_seed.sql`.
3. Project Settings > API Keys: copy the **service_role (secret)** key for the backend only. The **publishable** key is optional for this build (the browser never queries the database directly).

## 3. Environment variables
- `cp .env.example backend/.env` and fill `SUPABASE_SERVICE_ROLE_KEY`, `JWT_SECRET`, `ENCRYPTION_KEY` (generator commands are in the file).
- `cp frontend/.env.example frontend/.env` (set `VITE_API_URL`).
- Never commit `.env` (already in `.gitignore`).

## 4. Backend
```
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m app.create_admin admin "YourStrongPassword1"  # first admin
uvicorn app.main:app --reload --port 8000
python -m pytest -q                                     # 15 tests, no Supabase needed
```
## 5. Frontend
```
cd frontend && npm install && npm run dev      # http://localhost:5173
```
Log in as the admin > **AI settings** > paste Gemini API key > Test connection > enable.

## 6. Deploy
- **Backend** (not Vercel): Render/Railway/Fly using `backend/Dockerfile` (or `backend/render.yaml`). Set env vars, and `CORS_ORIGINS` to your Vercel URL.
- **Frontend on Vercel**: push to GitHub > Vercel > Import repo > Root Directory `frontend` > env `VITE_API_URL=https://YOUR-BACKEND/api` > Deploy. `vercel.json` handles SPA routing.
- **GitHub**: `git init && git add . && git commit -m "CareerPilot AI" && git remote add origin <url> && git push -u origin main`.

## Architecture & security
- Browser -> FastAPI -> Supabase (service key server-side). All tables have RLS enabled with no anon/authenticated policies, so the publishable key cannot read data; the backend scopes every query to the logged-in user.
- Passwords: bcrypt. Sessions: signed JWT. Gemini key: Fernet-encrypted in `ai_settings`.
- Password reset: no email service needed. User requests a reset on the login page, admin creates a one-time 1-hour link in Users > user > Create reset link.
- Desktop (Tauri) and Android (Capacitor) packaging: see `desktop/` and `mobile/`.
