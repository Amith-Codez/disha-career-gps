# Disha — Career GPS

> A deterministic + Gemini-powered personal AI career GPS for Class 10 graduates in Telangana that builds a concrete roadmap, generates constrained weekly action plans, and recalculates when life changes.

**Live demo:** `https://disha-career-gps.vercel.app` *(placeholder — deploy via Cloud Run or Vercel below)*

---

## Problem & Persona

> "Build a personal AI career companion that understands a student and keeps guiding them to their goal. Not another job portal, resume builder or chatbot. Something that actually guides a student."
> — PromptWars × InTheLoop, *"AI-Powered Career OS"*

- **Persona:** A student who has just completed **Class 10 (SSC) in Telangana, India**, unsure which stream to choose (Intermediate MPC/BiPC/MEC, Polytechnic via TG POLYCET, Design via UCEED/NID, or ITI Apprenticeship).
- **Building blocks implemented:**
  - **Block 1 — Discover your career:** 10-question RIASEC-weighted interest quiz + practical constraints (budget, max years before earning, willingness to relocate).
  - **Block 2 — Build your career roadmap:** Top 3 curated Telangana pathways ranked deterministically, compared side by side with fit %, exams, first jobs, honest risks, and dated milestone timelines tagged across all 5 Career OS lifecycle stages (*Learn*, *Build & showcase*, *Opportunities*, *Professional identity*, *Jobs*).
  - **Block 8 — Personal AI career agent:** Weekly tasks constrained by available hours and load factor, `.ics` calendar export, and weekly check-ins that recalculate pace or propose interest-triggered route switches with explicit student approval.
- **Why Disha is NOT a chatbot, job portal, or resume builder:** There is no open-ended chat window, no job-scraping feed, and no CV generator. Every decision, score, timeline date, and reroute proposal comes from curated Telangana pathway data (`app/data/routes.json`) and pure deterministic Python rules (`app/engine/`), with Gemini used solely for bounded personalisation and phrasing.

---

## Evaluation Scorecard

| Criterion | What is implemented | Files |
| :--- | :--- | :--- |
| **Code Quality** | Python 3.12 strict type hints (`mypy --strict`), Google-style docstrings on every module/class/function, Ruff lint & format checks, single-source constants in `app/config.py`, modular pure-function engine, vanilla ES modules with zero build step. | `pyproject.toml`, `app/config.py`, `app/schemas.py`, `app/engine/*.py`, `public/*.js` |
| **Security** | Strict CSP (`script-src 'self'`, `style-src 'self'`, `frame-ancestors 'none'`), security headers middleware, sliding-window per-IP rate limiter (`30 req/min` → `429`), `32 KB` body size limit (`413`), Pydantic v2 `extra="forbid"` schemas, HTML/control-char sanitisation, `<student_note>` prompt-injection isolation, zero `innerHTML`/`eval`/inline styles/scripts, non-root container user. | `app/security.py`, `app/ratelimit.py`, `app/schemas.py`, `app/ai/gemini.py`, `SECURITY.md`, `Dockerfile`, `vercel.json` |
| **Efficiency** | Zero-API deterministic scoring/ranking/timeline/reroute engine; only 2 bounded Gemini call types cached via TTL+LRU (`3600s`, `256` entries) with `8s` timeout; async FastAPI endpoints; GZip middleware; static `Cache-Control`; zero-dependency frontend `< 50 KB`; multi-stage `python:3.12-slim` image. | `app/main.py`, `app/ai/gemini.py`, `app/engine/*.py`, `public/*`, `Dockerfile` |
| **Testing** | Comprehensive pytest suite with `>= 95%` branch coverage (`pytest-cov`), unit tests for every engine rule, schema bounds, sanitiser, rate limiter, CSP/security headers, mocked Gemini success/malformed/timeout/offline fallback, frontend HTML/size/DOM hygiene, and deployment config. | `tests/*.py`, `.github/workflows/ci.yml` |
| **Accessibility** | WCAG 2.2 AA compliance: `lang="en"`, skip link, single `h1` with logical heading hierarchy, explicit `<label for>` + `<fieldset>/<legend>` radio tiles (`48px+` targets), `>= 4.5:1` contrast across all colour blocks and dark mode, focus movement on step change, `aria-live="polite"`, `role="progressbar"`, `prefers-reduced-motion`, `320px` responsive layout. | `public/index.html`, `public/styles.css`, `public/app.js`, `tests/test_frontend.py` |
| **Problem Statement Alignment** | Built specifically for Class 10 Telangana students (TG EAPCET, TG POLYCET, TG ECET, NEET-UG, UCEED/NID, ITI NAPS); student owns route selection and route-change approval; recalculates weekly pace on exams/completion/new interests; full offline fallback. | `app/data/routes.json`, `app/engine/*.py`, `app/api/routes.py`, `public/*` |

---

## Requirements Traceability

| Expected Deliverable / Requirement | Disha Feature | File(s) | Test(s) |
| :--- | :--- | :--- | :--- |
| 10-question interest & constraints discovery | 10-item RIASEC quiz + budget, study years (`2–7`), relocation | `public/index.html`, `public/app.js`, `app/schemas.py` | `test_assessment_valid_and_name_sanitised`, `test_assessment_rejects_invalid_inputs` (`tests/test_schemas.py`) |
| Deterministic career fit scoring & ranking | Cosine similarity × constraint penalties, top-3 tie-break | `app/engine/scoring.py`, `app/engine/ranking.py` | `test_compute_route_fit_matches_cosine_and_penalties` (`tests/test_scoring.py`), `test_rank_routes_returns_top_three_for_personas` (`tests/test_ranking.py`) |
| Curated Telangana post-Class-10 catalog | 6 pathways (`mpc-btech-cse`, `polytechnic-ecet`, `bipc-health`, `mec-commerce-ca`, `design-bdes`, `iti-apprentice`) across 5 Career OS blocks | `app/data/routes.json`, `app/data/__init__.py` | `test_routes_catalog_has_six_telangana_routes`, `test_every_route_covers_all_five_career_os_blocks` (`tests/test_config_and_data.py`) |
| Route comparison & explicit student choice | 3 route cards with fit %, exams, jobs, AI why/risk, manual **Choose this route** | `app/api/routes.py`, `public/app.js` | `test_post_routes_offline_and_mocked_gemini` (`tests/test_api.py`) |
| Dated milestone timeline | Sequential non-overlapping dates from start date, Career OS block tags | `app/engine/timeline.py`, `app/api/routes.py` | `test_build_roadmap_creates_sequential_non_overlapping_dates` (`tests/test_timeline.py`), `test_post_plan_success_and_404` (`tests/test_api.py`) |
| Weekly action plan + `.ics` calendar export | 3–5 tasks scaled by hours/load, progress ring, RFC 5545 `.ics` download | `app/engine/planner.py`, `public/ics.js`, `public/app.js` | `test_build_week_plan_normal_and_extreme_bounds` (`tests/test_planner.py`), `test_post_week_fallback_mocked_and_404` (`tests/test_api.py`) |
| Weekly check-in & GPS recalculation | `<40%` lighter (`×0.7`), `>90%` 2-week streak (`×1.2`), exam note (`×0.6`), interest shift proposal with transferable-skill diff | `app/engine/reroute.py`, `app/api/routes.py`, `public/app.js` | `test_reroute_*` (`tests/test_reroute.py`), `test_post_checkin_success_and_404` (`tests/test_api.py`) |
| Bounded Gemini personalisation + offline fallback | `explain_fit` & `weekly_tasks` with schema validation, TTL/LRU cache, `8s` timeout, template fallback | `app/ai/gemini.py` | `test_explain_fit_*`, `test_weekly_tasks_*`, `test_gemini_timeout_triggers_fallback` (`tests/test_gemini.py`) |
| Security, rate limiting, CSP & accessibility | Strict CSP/headers, `30/min` rate limiter, `32 KB` body cap, input sanitisation, WCAG 2.2 AA UI `< 50 KB` | `app/security.py`, `app/ratelimit.py`, `public/*` | `test_sanitiser_helpers`, `test_sliding_window_rate_limiter_*` (`tests/test_security_and_ratelimit.py`), `test_index_html_accessibility_and_csp_hygiene`, `test_frontend_bundle_size_and_safe_dom_apis` (`tests/test_frontend.py`) |
| Deployment & CI automation | CI workflow, multi-stage non-root Dockerfile, Cloud Run & Vercel config | `.github/workflows/ci.yml`, `Dockerfile`, `api/index.py`, `vercel.json` | `test_vercel_config_and_entrypoint`, `test_dockerfile_non_root_and_port` (`tests/test_deployment.py`) |

---

## Architecture & Design Notes

```mermaid
flowchart TD
    UI["Browser UI (public/: vanilla HTML/CSS/ES Modules + localStorage)"] -->|"JSON over same-origin /api/*"| MW["FastAPI Middleware: SecurityHeaders -> RateLimit -> BodySizeLimit -> GZip"]
    MW --> API["FastAPI Router (app/api/routes.py + Pydantic v2 schemas)"]
    API --> ENG["Deterministic Engine (app/engine/: scoring, ranking, timeline, planner, reroute)"]
    ENG --> DATA["Curated Knowledge Base (app/data/routes.json)"]
    API --> AI["Gemini Layer (app/ai/gemini.py): explain_fit & weekly_tasks + TTL/LRU cache"]
    AI -->|"GEMINI_API_KEY set"| GEM["Google Gemini API (google-genai, 8s timeout, response_schema)"]
    AI -->|"No key / timeout / invalid JSON"| FB["Offline Template Fallback (routes.json)"]
```

**Core principle — "the LLM never decides numbers":**
1. Fit percentages, constraint penalties, tie-breaking, milestone dates, task counts, load-factor adjustments, and route-switch proposals are computed purely in `app/engine/`.
2. Gemini is invoked in only two places (`explain_fit` and `weekly_tasks`), both strictly schema-validated with Pydantic and backed by deterministic fallbacks from `app/data/routes.json`.
3. Student free text (`name`, check-in `note`) is stripped of HTML/control characters, length-bounded, and isolated inside `<student_note>...</student_note>` tags with explicit data-only system instructions.

---

## Run Locally

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # Optional: add GEMINI_API_KEY; works offline without it
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000`.

## Run Tests & Quality Checks

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
mypy app
pytest
```

## Deploy

### Google Cloud Run

```bash
gcloud run deploy disha-career-gps \
  --source . \
  --region asia-south1 \
  --allow-unauthenticated \
  --set-env-vars GEMINI_MODEL=gemini-3.5-flash-lite
```

*(Store `GEMINI_API_KEY` in Cloud Run secrets or `--set-env-vars` if live Gemini personalisation is desired; omit it to run in deterministic offline mode.)*

### Vercel

`vercel.json` routes `/api/*` to the FastAPI ASGI entrypoint in `api/index.py` and serves `public/` with matching CSP and security headers:

```bash
vercel deploy --prod
```

## Environment Variables

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | *(empty)* | Google Gemini API key. Leave unset to run in full offline template fallback mode. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model ID used by `google-genai`. |
| `LOG_LEVEL` | `INFO` | Optional application log verbosity. |

---

## Accessibility Statement

Disha targets **WCAG 2.2 Level AA**:
- Semantic landmarks (`<header>`, `<nav>`, `<main>`, `<footer>`), skip-to-main-content link, one `<h1>`, and sequential `<h2>`/`<h3>` hierarchy.
- Keyboard-first navigation with visible `:focus-visible` outlines, step-heading focus transfer, and `48px+` radio/checkbox targets.
- Text contrast `>= 4.5:1` verified across every colour-blocked section (`terracotta`, `cream`, `forest`, `navy`, `mustard`, `postal red`, `ink`) and dark mode (`color-scheme: light dark`).
- Screen-reader announcements via `aria-live="polite"`, `role="progressbar"` with `aria-valuenow`, and full `prefers-reduced-motion` support.
- Responsive mobile-first layout verified down to `320px` width without horizontal scrolling.

## Security Notes

See [`SECURITY.md`](SECURITY.md) for the full security architecture, headers, rate limiting, and vulnerability disclosure instructions.

## Limitations

- **Curated scope:** Covers 6 representative Telangana post-Class-10 pathways; exam dates, seat quotas, and fee structures change annually and must be verified on official portals (TGBIE, TGCHE, NTA, IIT Bombay UCEED, NAPS).
- **Local-only persistence:** Progress is stored in browser `localStorage` (`disha.career_gps.v1`) with no cloud sync; use **Export plan (JSON)** to back up or transfer a plan.
- **In-memory rate limiting:** The `30 req/min` sliding-window limiter is per-process in-memory; multi-instance serverless deployments rely on platform edge limits in addition to per-worker throttling.
