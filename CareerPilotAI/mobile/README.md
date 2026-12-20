# Android APK (Capacitor)
1. Set `frontend/.env`: `VITE_API_URL=https://YOUR-BACKEND/api`; add `https://localhost,capacitor://localhost` to backend `CORS_ORIGINS`.
2. `cd mobile && npm install && npm run add:android && npm run sync && npm run open` (Android Studio opens).
3. Copy `android-icons/mipmap-*/` over `android/app/src/main/res/` for the launcher icons; `splash.png` is the splash source.
4. Build > Build APK(s). Use HTTPS for the backend (mixed content is blocked).
