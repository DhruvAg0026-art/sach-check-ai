# Hosted demo

The hosted demo uses a Vercel static frontend and a Render FastAPI service. The frontend routes `/api/*` to the Render API. Live provider execution stays disabled (`API_ENABLE_LIVE=false`); no Google or Tavily credentials are required for the offline demo.

## Render API

Import the repository as a Blueprint using `render.yaml`. The API runs from `backend`, binds to `0.0.0.0:8000`, and exposes `/api/v1/health` for its health check.

## Vercel frontend

Import the same repository as a Vercel project with **Root Directory** set to `frontend` and framework **Vite**. The `frontend/vercel.json` file proxies API requests to Render and sends client-side routes to the SPA entry point.

## Demo limits

The API stores reports in local generated directories. On a free Render instance, reports can be lost when the service restarts or redeploys. Treat this as an offline demo with synthetic questions and data, not a durable or private workspace. Do not enable live execution or add provider keys without a separately reviewed budget and authorization.
