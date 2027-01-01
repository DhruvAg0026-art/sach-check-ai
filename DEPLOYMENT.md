# Deploy the hosted demo

The repository includes a Vercel static frontend and a Render FastAPI service. The supported public deployment is a **synthetic offline demo**. Keep provider execution disabled and do not store private data in it.

## Render — backend

1. Import the repository as a Render Blueprint using [render.yaml](render.yaml).
2. Confirm root directory `backend`, build command `pip install -r requirements.txt`, start command `python main.py` and health endpoint `/api/v1/health`.
3. Keep `API_HOST=0.0.0.0` and `API_ENABLE_LIVE=false`. The local API default port is 8000. Do not add Gemini or Tavily credentials to the public demo.
4. Confirm the deployed health endpoint returns success; inspect `/api/v1/capabilities` and confirm live execution is disabled.

## Vercel — frontend

1. Import the same GitHub repository, choose **Vite**, set Root Directory to `frontend`, install with `npm ci` and build with `npm run build` (output `dist`).
2. [frontend/vercel.json](frontend/vercel.json) proxies `/api/*` to `https://sach-check-ai-arena-api.onrender.com` and falls back to `index.html` for SPA navigation. If the Render URL changes, update the proxy destination on a feature branch.
3. Deploy from `main` after the PR checks. Use branch previews for review. The frontend needs no credentials; GitHub Pages alone would not host the FastAPI backend.

## Manual smoke checklist

- [ ] Frontend loads on desktop and mobile; backend health is online.
- [ ] AI Arena accepts a mock curated question and a mock custom question.
- [ ] Job polling, partial/complete report display, History and saved benchmark work.
- [ ] Refreshing a nested route still opens the SPA.
- [ ] Live mode is disabled, no private reports are exposed, and no keys are shipped to the client.

The GitHub commit deployment status can confirm a build, but it cannot confirm runtime configuration or provider security. Recheck these items after changing deployment settings.

## Limits and production gates

A free hosted instance can sleep or restart. Reports live in local generated directories and may be lost on restart/redeploy; in-memory history and pending jobs are not durable. Use saved synthetic artifacts as the demo fallback. The MVP has no per-user authentication or report authorization, so treat any hosted data as potentially public.

Before enabling public live execution, implement authentication and per-report authorization, isolated durable storage, data retention/deletion, input abuse controls, rate limits and hard spending quotas across requests, server-side secrets and HTTPS. CORS and per-job budgets alone are not access control or global cost protection. Review deployment settings separately from code changes.
