# WeatherRoute

Picks the safest truck route by checking the weather **where the truck will be, at the time it gets there**.

**Live:** app https://weatherroute-app.vercel.app · API docs https://weather-aware-truck-routing-six-rosy.vercel.app/api/docs/

## How it works

1. Enter origin, destination, departure time, load weight and checkpoint spacing (10 / 25 / 50 mi).
2. The app finds up to 3 routes and places checkpoints along each one.
3. For each checkpoint it estimates the arrival time and fetches the forecast for that hour.
4. Each route is rated **Low · Moderate · High · Severe · No Travel**. The app recommends the safest one and explains why.

## Features

- Place search with suggestions
- Up to 3 routes compared side by side (distance, time, risk miles)
- Colour-coded checkpoints on an interactive map; click one for its details
- 48-hour weather heatmap (rain, wind, snow) with a time slider
- Optional rest and fuel stops
- Light / dark / system theme; works on phone, tablet and desktop
- Every analysis is saved

Risk comes from wind, rain and snow. Heavy loads in strong wind raise it. Full thresholds: [docs/METHODOLOGY.md](docs/METHODOLOGY.md).
**Limits:** no bridge-height or road-weight checks; forecasts reach about 16 days ahead.

## Tech stack

| Part | Tech |
|---|---|
| Frontend | React, Tailwind CSS, Leaflet, Recharts (Vite) |
| Backend | Python, Django REST Framework |
| Database | PostgreSQL |
| Routes, places, map tiles | Geoapify (free key) |
| Weather | Open-Meteo (free, no key) |

## Run locally (Windows)

Needs Python 3.12+, Node.js 20+, and PostgreSQL (or Docker).

```powershell
# 1. Settings: copy the template, then fill in DB_PASSWORD, GEOAPIFY_API_KEY, VITE_GEOAPIFY_API_KEY
copy .env.example .env

# 2. Database (or with Docker: docker compose up -d db; the password is then "postgres")
psql -U postgres -c "CREATE DATABASE weather_truck_routing;"

# 3. Backend (one time)
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python manage.py migrate
cd ..

# 4. Start the app and the API together
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Free Geoapify keys: https://myprojects.geoapify.com

## Deploy (Vercel)

Two Vercel projects from the same repo. Pushing to `master` deploys both.

| Project | Root directory | Environment variables |
|---|---|---|
| API | `backend` | `SECRET_KEY`, `DATABASE_URL` (e.g. Neon Postgres), `GEOAPIFY_API_KEY`, `CORS_ALLOWED_ORIGINS` = frontend URL |
| Frontend | `frontend` | `VITE_API_BASE_URL` = `https://<api-domain>/api`, `VITE_GEOAPIFY_API_KEY` |

- Vercel detects Django automatically. The database migrations run on the first request of each new instance; set `RUN_MIGRATIONS_ON_START=0` to turn this off.
- After changing environment variables, redeploy.
- Other hosting: `render.yaml` (Render) and `docker-compose.yml` are included.

## Tests

```powershell
cd backend;  .\.venv\Scripts\python -m pytest
cd frontend; npm test
```

Quick manual check: Dallas, TX → Denver, CO, then **Analyze Routes**. You should see up to 3 routes, one marked **Recommended**, and coloured checkpoints on the map.

## More

Developer reference: [docs/TECHNICAL.md](docs/TECHNICAL.md) · Rules and assumptions: [docs/METHODOLOGY.md](docs/METHODOLOGY.md)
