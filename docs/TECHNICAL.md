# WeatherRoute — technical reference (developer details)

React + Django app that compares **three route options** for a truck by the weather it will actually meet: forecast
is sampled every 10 / 25 / 50 miles **at the truck's estimated arrival time at each checkpoint**, classified with the
assessment's wind / rain / snow and **load-weight** rules, and the routes are ranked (fewest Severe miles → fewest High
miles → lowest average risk → shortest time). Routes, checkpoints, ETAs and a **0–48 h weather heatmap** are shown on
an interactive Leaflet map on Geoapify tiles.

> Source of truth: `Requirements/fs-assessment-spotter.pdf`. Interpretation choices are in [`METHODOLOGY.md`](METHODOLOGY.md).

## Features

* Origin / destination autocomplete (Geoapify Geocoding), departure date + time, load weight, **vehicle type (Geoapify truck modes)**, checkpoint interval (10 default / 25 / 50).
* Optional **rest breaks & fuel stops** (checkbox): simplified US hours-of-service simulation that delays ETAs, weather lookups and arrival; stops are shown on the map and in a list.
* Up to **3 distinct** routes. Geoapify returns one route per request, so alternatives are collected by varying route `type` (balanced / short / less_maneuvers) and, if needed, `avoid` (highways / tolls); duplicates are dropped and any shortfall is explained, never faked.
* Checkpoints positioned by cumulative distance along the geometry, **ETA from per-segment durations**, weather by ETA.
* Exact risk rules incl. strict `>` load rules; unit tests on every boundary.
* Miles-based risk (Low / Moderate / High / Severe / **No Travel** shown separately) and distance-weighted average risk.
* Lexicographic recommendation with a plain-language reason, comparisons, and prominent No Travel warnings.
* Map: all routes, selection, recommended emphasis, risk-coloured checkpoints (click → ETA, wind/rain/snow, per-hazard + load-adjusted risk), origin/destination markers, legend.
* Heatmap (rain / wind / snow) over the corridor with a **0–48 h slider**, play button, legend with units; slider stops at the last hour with real data.
* Resilience: batched + cached weather calls, retries with back-off, rate-limit handling, timeouts, safe error messages, throttling.
* Persistence of every analysis in PostgreSQL (history endpoints).
* Scalability: directions / geocoding / weather responses cached (Redis-ready), concurrent weather batches, identical recent analyses reused (`X-Analysis-Reused` header, HTTP 200), compute/persist split ready for a background worker, swappable routing / geocoding / weather providers, per-endpoint throttles.

## Stack

| Layer | Tech |
|---|---|
| Frontend | React 18, Vite 6, JavaScript, Tailwind CSS 4, Leaflet + leaflet.heat, TanStack Query + Axios, Recharts, Lucide, Vitest + Testing Library |
| Backend | Python, Django 5.2, Django REST Framework, drf-spectacular (OpenAPI), PostgreSQL (psycopg 3), WhiteNoise, gunicorn |
| APIs | Geoapify (Routing, Geocoding autocomplete, raster Map Tiles), Open-Meteo forecast (no key) |

## Architecture

```
React SPA ──HTTP/JSON──▶ Django REST API ──▶ Geoapify Geocoding / Routing
 (Leaflet map on Geoapify │  apps/analysis  (orchestrator + persistence)   ──▶ Open-Meteo (batched, cached)
  tiles, TanStack Query)   │  apps/routing   (geocoding, directions, geometry, checkpoints)
                           │  apps/weather   (Open-Meteo client, heatmap grid, WeatherObservation)
                           │  apps/risk_engine (pure Python: thresholds, load rules, metrics, ranking)
                           └─ PostgreSQL (RouteAnalysis → RouteOption → Checkpoint → WeatherObservation)
```

`analyze` flow: resolve locations → find ≤3 distinct routes → generate checkpoints + ETA offsets → **one batched, de-duplicated weather fetch** for all checkpoints of all routes → risk per checkpoint → risk miles per route → rank → persist → respond.
The risk engine has no Django/HTTP dependencies, so it is trivially unit-testable.

## Project structure

```
weather-aware-truck-routing/
├── backend/
│   ├── config/settings/{base,development,production,test}.py, urls.py, wsgi.py
│   ├── core/                      http.py (retry/timeout), providers.py (provider loader), exceptions.py, exception_handler.py
│   ├── apps/
│   │   ├── routing/services/      geocoding_service, routing_service, checkpoint_service, geometry
│   │   ├── weather/               models (WeatherObservation), services/{weather_service, heatmap_service}
│   │   ├── risk_engine/           constants, services/{risk_calculator, load_rules, route_metrics, route_recommender}
│   │   └── analysis/              models, serializers, views, urls, services/route_analysis
│   ├── tests/{unit,integration}/  164 tests
│   ├── requirements.txt · requirements-dev.txt · pytest.ini · Dockerfile
├── frontend/src/
│   ├── app/ (App)  pages/Dashboard.jsx  components/ (Header, ui/)  lib/ (api, risk, format, weatherLayers, hooks)
│   └── features/
│       ├── route-planner/ RouteForm, LocationInput, validation
│       ├── routes/        RouteCard, RouteComparison, RouteCompareChart, RiskBreakdown
│       ├── map/           RouteMap, RouteLayers, CheckpointMarkers, CheckpointDetails, MapLegend, MapPanel
│       └── weather/       ForecastPanel, ForecastSlider, WeatherHeatmap, RiskLegend, useRouteForecast
├── .env.example  (the single env template)  ·  CLAUDE.md (living project notes)
├── docs/METHODOLOGY.md · docker-compose.yml · render.yaml · .github/workflows/ci.yml
└── Requirements/fs-assessment-spotter.pdf  (the assessment, one level above this folder)
```

## Environment variables

There is **one** env file for the whole project: `.env` in the repository root (copy `.env.example`). Django reads it
(`backend/config/settings/base.py`) and Vite reads it (`envDir: '..'` in `frontend/vite.config.js`). Only variables
prefixed `VITE_` reach the browser; everything else stays server-side. `.env` is git-ignored — **never commit it**.

| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Django secret (required in production) |
| `DEBUG`, `ALLOWED_HOSTS` | Dev toggle / host allow-list |
| `DB_NAME` `DB_USER` `DB_PASSWORD` `DB_HOST` `DB_PORT` | PostgreSQL (or a single `DATABASE_URL`) |
| `GEOAPIFY_API_KEY` | **Server-side** Geoapify key for Routing + Geocoding (restrict by IP in the Geoapify dashboard) |
| `GEOAPIFY_ROUTING_MODE` | Default vehicle mode: `truck` (default), `heavy_truck`, `medium_truck`, `light_truck`, `long_truck`, `truck_dangerous_goods`, `drive` |
| `OPEN_METEO_BASE_URL` | Forecast endpoint (no key needed) |
| `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS` | CORS |
| `DEFAULT_CHECKPOINT_INTERVAL`, `ROUTE_ALTERNATIVES` | Defaults (10, 3) |
| `VITE_API_BASE_URL` | API base URL used by the browser (default `http://localhost:8000/api`) |
| `VITE_GEOAPIFY_API_KEY` | Geoapify key used by the **browser for map tiles**. It is public, so create a *separate* key restricted to your site's HTTP referrers/origins; never reuse the server key |

Optional tuning (all commented in `.env.example`): `NO_TRAVEL_RANKING_POLICY`, `GEOAPIFY_ROUTE_TYPES`, `GEOAPIFY_EXTRA_AVOID`, `GEOAPIFY_BASE_URL`, `GEOCODING_COUNTRY`,
`WEATHER_CACHE_TTL_SECONDS`, `ROUTING_CACHE_TTL_SECONDS`, `GEOCODE_CACHE_TTL_SECONDS`, `WEATHER_MAX_WORKERS`,
`ANALYSIS_REUSE_SECONDS`, `ANALYZE_THROTTLE_RATE`, `GEOCODE_THROTTLE_RATE`, `REDIS_URL`, `ROUTING_PROVIDER`,
`GEOCODING_PROVIDER`, `WEATHER_PROVIDER`. Use two different Geoapify keys: a private one for the server and a referrer-restricted one for the browser.

## Run locally (Windows / PowerShell)

Prerequisites: Python 3.12+, Node 20+, PostgreSQL 14+ (or Docker), a free Geoapify account/API key (https://myprojects.geoapify.com).

### 1. PostgreSQL
Either use the Postgres you have installed:
```powershell
psql -U postgres -c "CREATE DATABASE weather_truck_routing;"
```
or Docker: `docker compose up -d db` (user `postgres`, password `postgres`, db `weather_truck_routing`).

### 2. Backend
```powershell
copy .env.example .env         # ONE file at the repo root; edit DB_PASSWORD, GEOAPIFY_API_KEY, VITE_GEOAPIFY_API_KEY
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py runserver     # http://localhost:8000  (docs: /api/docs/)
```
For a quick try without Postgres only: set `DB_ENGINE=sqlite` in `.env`.

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev                    # http://localhost:5173 (reads ../.env; set VITE_GEOAPIFY_API_KEY there)
```
Open http://localhost:5173, enter e.g. *Dallas, TX → Denver, CO*, pick a departure and load weight, press **Analyze Routes**.

## API

Interactive OpenAPI docs: `GET /api/docs/` (schema at `/api/schema/`). Errors always look like `{"error": {"code", "message", "details?"}}`.

| Method | Path | Description |
|---|---|---|
| GET | `/api/geocode/?q=` | Location autocomplete → `[{label, latitude, longitude}]` |
| POST | `/api/routes/analyze/` | Run an analysis (201) |
| GET | `/api/routes/{id}/` | Route summary + geometry |
| GET | `/api/routes/{id}/checkpoints/` | Checkpoints with weather, ETA and risks |
| GET | `/api/routes/{id}/forecast/` | Hourly corridor forecast, hours 0–48 after departure |
| GET | `/api/analyses/` · `/api/analyses/{id}/` | Recent history / a stored analysis |

`POST /api/routes/analyze/`
```json
{
  "origin": {"label": "Dallas, TX", "latitude": 32.78, "longitude": -96.8},
  "destination": {"label": "Denver, CO"},
  "departure_time": "2026-01-15T14:00:00Z",
  "load_weight_lbs": 42000,
  "checkpoint_interval_miles": 10,
  "vehicle_mode": "truck",
  "include_stops": false
}
```
`latitude/longitude` are optional (omitted → the server geocodes `label`). `include_stops` is optional (default `false`; adds simulated rest/fuel stops to ETAs, see METHODOLOGY §9). `vehicle_mode` is optional (`truck` default; one of `truck, heavy_truck, medium_truck, light_truck, long_truck, truck_dangerous_goods, drive`) and is stored with the analysis. `departure_time` must carry a timezone offset and be within −24 h … +15 days. Response (abridged): `routes[]` each with `id, name, rank, is_recommended, distance_miles, duration_minutes, arrival_time, eta_method, risk_miles{low,moderate,high,severe,no_travel,unknown}, average_risk, has_no_travel, geometry, checkpoints[]`; plus `recommendation{recommended_route_id, reason, ranking, risk_comparison, time_comparison, policy, warnings}` and `warnings[]` (fewer-than-3-routes, forecast gaps, the truck-routing disclaimer).

Status codes: `201` new analysis · `200` identical recent analysis reused (`X-Analysis-Reused: true`) · `400` validation · `422` location/route not found · `429` throttled · `502` upstream provider failure · `503` provider rate-limited or server not configured.

## Tests

```powershell
cd backend;  .\.venv\Scripts\python -m pytest         # 164 tests: every threshold, load rule, checkpoint interval, ETA, missing data, API failure, ranking, risk miles, endpoints
cd frontend; npm test                                  # 50 tests: validation, form behaviour, cards, checkpoint details, dashboard flow, heat scale, Leaflet layer wiring
cd frontend; npm run build                             # production build
```
External HTTP is mocked at the boundary in tests (`responses`); no test needs a Geoapify key. The Leaflet layers are smoke-tested in jsdom.

## Deployment

**Backend → Vercel** (live): root directory `backend`; Vercel's Django preset serves `config/wsgi.py` (no rewrites in `backend/vercel.json`). Set `SECRET_KEY`, `DATABASE_URL` (Neon), `GEOAPIFY_API_KEY`, `CORS_ALLOWED_ORIGINS`. Vercel hostnames are added to `ALLOWED_HOSTS` automatically. Migrations: `core/migrate_on_start.MigrateOnStartMiddleware` runs `migrate` once per instance on its first request (Postgres advisory lock; `RUN_MIGRATIONS_ON_START=0` disables).

**Backend → Render** (Blueprint in `render.yaml`: web service + managed PostgreSQL):
1. Push the repo to GitHub → Render → *New → Blueprint* → pick the repo.
2. Set secrets in the dashboard: `GEOAPIFY_API_KEY`, `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS` (your frontend URL), and adjust `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` to the Render hostname.
3. Migrations run in `preDeployCommand`. Production settings (`config.settings.production`) refuse to start without `SECRET_KEY`, force HTTPS, HSTS, secure cookies.
(`backend/Dockerfile` is provided for any container host; Railway/Fly work the same way with `DATABASE_URL`.)

**Frontend → Vercel / Netlify**: root directory `frontend`, build `npm run build`, output `dist` (`vercel.json` adds the SPA rewrite). Environment variables: `VITE_API_BASE_URL=https://<api-host>/api`, `VITE_GEOAPIFY_API_KEY=<tile key restricted to your frontend URL>`.

Free-tier hosts sleep when idle, so the first request can be slow; analysis of a long trip takes roughly 5–30 s (routing + batched forecasts).

## Known limitations

See [`METHODOLOGY.md` §10](METHODOLOGY.md). Most important: **routes are not truck-specific** (no bridge-clearance, weight-limit or truck-prohibition awareness); durations exclude breaks and truck speed limits; forecasts are model grid values limited to 16 days; caches are per-process unless `REDIS_URL` is set; analyses still run inside the request (no job queue yet — see CLAUDE.md).

## Status

Verified in development: backend tests (164), frontend tests (50), production build, a full backend request against the **live Open-Meteo API** earlier with a local stand-in for the since-replaced routing provider), CORS preflight, and migrations + the whole backend suite on PostgreSQL 18. Also verified live with real keys: Geoapify geocoding, 3 distinct truck routes with step-based ETAs, live weather per checkpoint ETA, the 0–48 h forecast endpoint and tile access. **Deployed** on Vercel (frontend https://weatherroute-app.vercel.app, API https://weather-aware-truck-routing-six-rosy.vercel.app). **Not verified here:** the responsive/dark-theme UI at phone and tablet widths in a real browser.
