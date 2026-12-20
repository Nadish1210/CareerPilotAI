# Windows EXE (Tauri)
Wraps the same React frontend; it talks to the same FastAPI backend through `VITE_API_URL`.
1. Install Rust + Node. Set `frontend/.env`: `VITE_API_URL=https://YOUR-BACKEND/api` and add the app origins `tauri://localhost,http://tauri.localhost` to backend `CORS_ORIGINS`.
2. `cd desktop && npm install && npm run build` -> installer in `src-tauri/target/release/bundle/`.
Icons are pre-generated from the CareerPilot logo in `src-tauri/icons/`.
