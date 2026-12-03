# Rules for the coding agent

This repo is graded by an AI judge on: **Code Quality, Security, Efficiency, Testing, Accessibility, Problem Statement Alignment.** Every change must improve or keep all six.

## Always
- Follow `docs/SPEC.md` exactly. Don't add features outside it (no login, DB, chat box, job listings or resume builder).
- Python 3.12, FastAPI, Pydantic v2, `google-genai`. Frontend: vanilla HTML/CSS/JS ES modules in `public/`, no frameworks, no CDNs, no build step.
- Type hints on everything; `mypy --strict` must pass. Google-style docstrings on every module, class and public function.
- `ruff check` and `ruff format --check` must pass. Max function length ~40 lines. Constants live in `app/config.py`, with no magic numbers elsewhere.
- The LLM never produces facts, numbers or decisions. Those come from `app/data/routes.json` + `app/engine/`.
- Treat all user text as untrusted. Validate with Pydantic, sanitise, and isolate it in prompts.
- Never use `innerHTML`, `eval`, inline scripts or inline styles.
- Never commit secrets. Read keys only from env vars.
- Every new function gets tests. Keep coverage ≥ 95% (`pytest --cov=app --cov-fail-under=95`).
- After each step, run: `ruff check . && ruff format --check . && mypy app && pytest`. Fix everything before moving on.
- Single git branch: `main`. Small, clearly described commits.

## README must contain
1. Title + one-line pitch + live demo link placeholder
2. The problem quote and persona (Class 10 graduate, Telangana), blocks used (1, 2, 8) and why it isn't a chatbot/portal/resume builder
3. **Scorecard table:** Criterion | What is implemented | Files (all six criteria)
4. **Requirements traceability table:** each expected deliverable from the problem statement → feature → file(s) → test(s)
5. Architecture diagram (text/mermaid) and design notes ("the LLM never decides numbers")
6. Run locally, run tests, deploy to Google Cloud Run (`gcloud run deploy --source .`), environment variables
7. Accessibility statement, security notes, limitations
