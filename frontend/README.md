# SplitTogether web app

Mobile-first React + TypeScript + Vite + Tailwind PWA.

Authentication uses Firebase when `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN`,
`VITE_FIREBASE_PROJECT_ID` and `VITE_FIREBASE_APP_ID` are set at build time. Without them,
local development falls back to the development-token form; production builds require
Firebase.

```bash
npm install
npm run dev   # http://localhost:5173, proxies /api to http://localhost:8000
npm run lint
npm run build
```

See the [root README](../README.md) for the full stack, authentication modes, API contract and
screenshots. Screenshots live in [`docs/screenshots`](../docs/screenshots).
