# Methodology & interpretation decisions

The assessment PDF is short; these are the places where it is ambiguous and how this project resolves each one.
Everything here is implemented in `backend/apps/risk_engine` and `backend/apps/routing/services` and covered by tests.

## 1. Threshold boundaries

The printed table has overlapping endpoints ("25–34", "35–44" …). Convention used:

* Every category **includes its lower threshold and excludes its upper one**.
* Wind **No Travel is ≥ 55 mph** (as printed).
* Rain and snow **No Travel is strictly greater than** 1.00 in/hr and 3.0 in/hr (as printed). Exactly 1.00 in/hr rain or 3.0 in/hr snow is therefore **Severe**.
* Values are rounded to 4 decimals before comparison to remove unit-conversion float noise.

| | Low | Moderate | High | Severe | No Travel |
|---|---|---|---|---|---|
| Wind (mph) | < 25 | 25 – < 35 | 35 – < 45 | 45 – < 55 | ≥ 55 |
| Rain (in/hr) | < 0.10 | 0.10 – < 0.25 | 0.25 – < 0.50 | 0.50 – 1.00 | > 1.00 |
| Snow (in/hr) | < 0.5 | 0.5 – < 1.0 | 1.0 – < 2.0 | 2.0 – 3.0 | > 3.0 |

## 2. Load rules

Strict `>` on weight, applied to wind only, and they can only **raise** risk:

* wind ≥ 55 → No Travel (any load)
* 45 ≤ wind < 55 and load **> 30,000 lb** → No Travel (exactly 30,000 does not trigger)
* 35 ≤ wind < 45 and load **> 40,000 lb** → Severe (exactly 40,000 does not trigger)

Checkpoint overall risk = `max(load-adjusted wind, rain, snow)`. The API exposes the base `wind_risk`, the `load_adjusted_wind_risk`, and a `load_rule` string explaining any escalation.

## 3. Weather values and units

Open-Meteo is asked for `wind_speed_10m`, `rain`, `snowfall` with `wind_speed_unit=mph` and `precipitation_unit=inch`, so no manual conversion is done. Hourly `rain` / `snowfall` are the totals for the **preceding hour**, which *is* an hourly intensity (in/hr) — values are never summed or re-divided.

For an ETA *T*:

* wind (instantaneous) → nearest hourly step;
* rain / snowfall (preceding-hour totals, labelled by the hour they end) → the hour whose window (h−1, h] contains *T*.

`snowfall` is snow depth, not water equivalent, which matches the assessment's "inches of snow per hour".

**Missing data is never treated as "Low".** A checkpoint with no usable forecast (outside the 16-day horizon, API gap, failed batch) has `overall_risk = null`; its miles are reported as `unknown` and excluded from the average. If only some variables are missing, the available ones are used and a note is attached.

## 4. Checkpoints and ETAs

* Distances are cumulative great-circle (haversine) miles along the route geometry — not point sampling.
* Checkpoints at 0, N, 2N … plus the destination; a final partial interval simply ends at the destination. A regular checkpoint within 0.5 mi of the destination is merged into it.
* Geoapify gives every route **step** a `time` plus `from_index` / `to_index` into the leg geometry. Cumulative time at each geometry vertex is reconstructed from those (time inside a multi-vertex step is split by distance), legs are joined without duplicating the shared vertex, the result is scaled to the route's reported total time, and a checkpoint inside a step is timed by linear interpolation. No constant speed is assumed. If steps are missing or do not cover the geometry consistently, time is proportional to distance and the route reports `eta_method: "proportional_distance"`.
* `ETA = departure + cumulative travel time`; everything is timezone-aware UTC internally. The browser sends an ISO timestamp with offset and renders in the user's local zone.

## 5. Risk miles and average risk

Each checkpoint "owns" the stretch of road closest to it: from the midpoint with the previous checkpoint to the midpoint with the next (origin from mile 0, destination to the route end). Owned stretches tile the route exactly, so **risk miles always sum to total distance**.

Average risk uses `Low=1, Moderate=2, High=3, Severe=4, No Travel=5`, **weighted by miles** (not by checkpoint count), over miles with known weather.

## 6. Ranking and "No Travel"

Lexicographic sort on `(severe_miles, high_miles, average_risk, travel_minutes)` — no weighted score, so travel time can never beat a higher-priority safety metric. The response includes the full ranking, the sort keys, the first metric that separated the winner from the runner-up, and risk/time comparisons.

The assessment does **not** say how No Travel miles affect ranking. Rather than invent a rule silently, behaviour is configurable (`NO_TRAVEL_RANKING_POLICY`) and No Travel is always flagged:

| Policy | Behaviour |
|---|---|
| `strict_spec` (default) | Exactly the four printed priorities. No Travel is flagged (per route + a warning if the winner has No Travel while another route does not). |
| `no_travel_first` | Fewest No Travel miles becomes priority 0. |
| `no_travel_as_severe` | No Travel miles are added to the Severe-miles key. |

## 7. Route alternatives

Geoapify's Routing API returns **one route per request** and documents no "alternatives" parameter. Alternatives are therefore gathered by asking for different route *variants* and keeping only genuinely different results:

1. `type=balanced`, `type=short`, `type=less_maneuvers` (first three requests, in parallel);
2. only if fewer than 3 distinct routes were found, `type=balanced&avoid=highways`, then `avoid=tolls` (sequentially).

Two routes are duplicates when ≥ 97 % of one lies within 0.5 mi of the other and lengths are within 15 %. If fewer than 3 distinct routes exist the API returns what it has and a warning says how many variants were tried — routes are never duplicated or fabricated. Each route records which variant produced it (`provider_profile`, e.g. `truck/short`). Variants are configurable (`GEOAPIFY_ROUTE_TYPES`, `GEOAPIFY_EXTRA_AVOID`).

**Truck mode.** The user picks a Geoapify mode (`truck`, `heavy_truck`, `medium_truck`, `light_truck`, `long_truck`, `truck_dangerous_goods`, or `drive`). Each mode applies fixed vehicle limits documented by Geoapify (e.g. `truck`: 22 t / 4.1 m). The Routing API has **no request parameters for the truck's actual weight or dimensions**, so the load weight entered in the form is used only for the weather risk rules, never sent to the router.

## 8. Heatmap

`GET /api/routes/{id}/forecast/` returns real Open-Meteo hourly values for hour offsets 0–48 **after departure** at: every checkpoint of the route, plus points offset ±12 mi perpendicular to the route every ~25 mi (corridor width). Hours without data are flagged and the slider stops at the last real hour. The map's heatmap layer smooths colour between these points for display only; the sample dots carry the actual values.

## 9. Rest breaks and fuel stops (optional)

Off by default (`include_stops=false`), so the ETAs above are pure driving time. When enabled, each route's driving timeline is simulated and stops are inserted:

* a **30-minute break** after 8 h of driving since the last break/rest;
* a **10-hour rest** when 11 h of driving or the 14-hour on-duty window (stops count against it) is reached;
* a **20-minute fuel stop** about every 500 mi (not within 5 mi of the destination).

Stop positions are found by driving *time* along the route. Every later checkpoint's ETA is delayed by the stops completed before it, so weather is read at those later times; the route's total time (used for ranking) and arrival include the stops. Each stop is stored with position, arrival/departure and reason. Defaults are `HOS_*` / `FUEL_STOP_*` settings.

This is a **simplified planning model**: US property-carrying rules only, one driver, no sleeper-berth splits, no 60/70-hour cycle, no adverse-driving exceptions, stops placed on the road rather than at real truck stops. It is not a compliance tool.

## 10. Known limitations

* Routing uses Geoapify's fixed per-mode vehicle limits; the router is not told your truck's real dimensions or weight, so bridge-clearance / weight-limit legality for your exact vehicle is **not guaranteed** (the `drive` mode is not truck-aware at all). Travel times exclude breaks and hours-of-service unless the optional stops simulation (§9) is on.
* Alternatives depend on Geoapify returning different roads for different `type`/`avoid` variants; for some trips only 1–2 distinct routes exist. Each extra variant costs one routing request (credit) on the free plan (3,000 credits/day, ~5 requests/s).
* Open-Meteo gives model grid-cell values (≈ 1–11 km), not point observations; the 16-day limit bounds departure dates.
* Weather is cached in process memory (15 min). With several gunicorn workers each has its own cache; set `REDIS_URL` (and `pip install redis`) to share one cache across workers.
* ETAs use typical-speed durations; weather itself does not slow the truck in the model.
