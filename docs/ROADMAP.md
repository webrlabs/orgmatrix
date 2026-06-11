# OrgMatrix — Production & Impact Roadmap

_Last updated: 2026-06-10_

This document is the working plan for taking OrgMatrix from a working prototype
to a deployed product that delivers real value. It is grounded in a hands-on
functional audit (every major flow was exercised against the database via
Django's test client, plus a live login and AI smoke test).

---

## 1. What OrgMatrix is

A Django 5.2 web app for **organizational resource management**: it tracks
people and their skills, projects and their required skills, and automatically
**matches** people to projects/tasks. On top of that core it layers:

- Task/milestone/deliverable tracking with a drag-and-drop kanban dashboard,
  work-hour logging, Gantt charts, and an org chart.
- A knowledge base of documents with an approval workflow.
- An **AI workflow engine** (LLM "action" steps + human approvals + notifications)
  and an AI chat assistant with ~30 tools over the database.

**Stack:** Django 5.2 · Bootstrap 5.3 (custom NETL "Illuminating Logic" dark
theme) · SQLite (dev) / Postgres (prod) · LiteLLM + pydantic-ai (OpenAI/Anthropic/
Google/Ollama/vLLM) · deployed on Heroku.

---

## 2. Current state — verified working

The fundamentals are real, not just rendering. All of the following were
exercised end-to-end and confirmed:

| Area | Status |
|---|---|
| Auth gate (login required, standalone login screen, error on bad creds) | ✅ Working |
| People: list / detail / profile edit / org chart | ✅ Working |
| Projects / Tasks / Milestones / Deliverables: create → save round-trips | ✅ Working |
| Task `required_skills` parsing (comma string → list) | ✅ Working |
| Kanban drag-drop status API + work-hour logging | ✅ Working |
| Skill matching (recompute produced 42 project + 84 task matches) | ✅ Working |
| Documents: upload / store / download | ✅ Working |
| Workflow engine: AI step → approval task → notification email → completion | ✅ Working |
| UI: dark/light theme defaulting to OS, sidebar shell, decluttered pages | ✅ Working |

**Conclusion:** the data model, CRUD, matching, and workflow engine are past
prototype quality. The gaps below are operational hardening and depth — not
"does the core work."

---

## 3. Known issues & gaps

### 3a. Deployment blockers (must fix before real use)

| # | Issue | Evidence / Location | Impact |
|---|---|---|---|
| B1 | **Uploaded files vanish** on every dyno restart/deploy | `MEDIA_ROOT` on ephemeral disk | Resumes & documents lost — data loss |
| B2 | **Password-reset email never sends** in production | `EMAIL_BACKEND = console` in [production_settings.py](../orgmatrix/production_settings.py) | "Forgot password" is non-functional |
| B3 | **AI not verified on a real network** | Live call blocked in audit sandbox | AI features may or may not work in prod — unconfirmed |
| B4 | Pending uncommitted settings change must ship | working tree `production_settings.py` (LOGIN_URL etc.) | Auth gate 404s in prod if not deployed |

### 3b. Robustness / correctness (TLC)

| # | Issue | Location | Impact |
|---|---|---|---|
| R1 | **Silent AI failures** — a failed LLM call returns its error string as the "result" and the step is marked *completed* | [executor.py:211](../app/llm/executor.py#L211-L222), [workflow_engine.py](../app/workflow_engine.py) `_execute_ai_step` | Failed AI steps look successful; garbage flows downstream |
| R2 | **No automated tests** — `app/tests.py` is empty | [tests.py](../app/tests.py) | Every change risks silent regressions |
| R3 | vLLM token counting uses `.get()` on a non-dict | [executor.py:205](../app/llm/executor.py#L205) | Breaks only if vLLM provider is selected |
| R4 | Resume parsing depends entirely on the LLM (spaCy removed); regex fallback only extracts an email | [nlp_resume_parser.py](../app/nlp_resume_parser.py) | No key → no useful resume parsing |
| R5 | AI steps run **synchronously in the request** | workflow engine | A slow LLM call blocks the web worker; no retry/queue |

### 3c. Quality / depth (impact-limiting)

| # | Issue | Impact |
|---|---|---|
| Q1 | **Matching is naive** — plain skill-string overlap; no synonyms ("JS" ≠ "JavaScript"), no weighting, no capacity/availability | Not yet decision-grade for staffing |
| Q2 | Parallel/mixed workflow routing exists in the model but the engine runs steps strictly in order | Advertised capability not delivered |
| Q3 | `document_upload` workflow step pauses a run but has no resume UI | Dead-end step type |
| Q4 | No notion of person **capacity/availability** beyond logged hours | Can't prevent over-allocation |

### 3d. Security / ops hygiene (good + to-watch)

- ✅ `.env` is gitignored and **not committed** — the OpenAI key is safe.
- ✅ Production: `DEBUG=False`, HSTS, secure cookies, SSL proxy header, env-driven `ALLOWED_HOSTS`.
- ⚠️ Dev `settings.py` has a hardcoded `SECRET_KEY` and `DEBUG=True` (acceptable for local only — never used in prod).
- ⚠️ No error monitoring (Sentry) or structured logging in production.
- ⚠️ No rate limiting on AI endpoints (cost-control risk once keys are live).

---

## 4. Roadmap

### Phase 0 — Ship a deployment that doesn't lose data (target: this week)

Goal: a live app people can use without losing uploads or getting stuck on auth.

- [ ] **B4** Commit pending `production_settings.py` change; confirm `LOGIN_URL`,
      `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL` are set in prod.
- [ ] **B1** Add S3 media storage (`django-storages[boto3]`): a bucket + 4 config
      vars + a storage backend in `production_settings.py`. Verify an uploaded
      resume survives a `heroku restart`.
- [ ] **B2** Add a transactional email add-on (SendGrid/Mailgun) and switch the
      prod `EMAIL_BACKEND` to SMTP + set `DEFAULT_FROM_EMAIL`. Verify a real
      password-reset email arrives.
- [ ] **B3** Verify AI live: open "Test AI Prompts" and run one prompt; confirm a
      real completion (not an error string).
- [ ] Set `SITE_URL` config var so workflow notification emails link correctly.
- [ ] Create the first real admin/user; smoke-test login → dashboard on prod.

**Done when:** deploy is live, uploads persist, password reset emails arrive, and
one AI prompt returns a real result.

### Phase 1 — Make it trustworthy (target: 2–3 weeks)

Goal: safe to change and observable in production.

- [ ] **R2** Stand up `pytest-django`; cover: each create flow, the matching
      computation, the workflow engine happy-path + an approval, and the auth
      gate. (These are exactly the paths that broke before.)
- [ ] **R1** Fix AI error handling: `execute_prompt` should signal failure (flag
      or raise); the engine must mark the step **failed** on AI error instead of
      storing the error text as output. Add a test that asserts this.
- [ ] **R5** Move AI step execution off the request path — a lightweight queue
      (Django-Q / RQ / Celery) or at minimum a timeout + retry around the call.
- [ ] Add **Sentry** (error tracking) and structured request logging.
- [ ] Add basic **rate limiting / usage caps** on AI endpoints to bound spend.
- [ ] CI: run the test suite + `manage.py check` + `makemigrations --check` on push.

**Done when:** the suite is green in CI, a forced AI failure is visibly a failed
step, and prod errors show up in Sentry.

### Phase 2 — Make it valuable: own the "staff a project" workflow (target: 4–6 weeks)

Goal: become the best tool for one job an org actually does. The strongest
candidate already exists end-to-end:

> **Define a project's required skills → see ranked candidates with capacity →
> assign people → track hours/FTE against the plan.**

- [ ] **Q1** Upgrade matching: skill normalization/synonyms, weighted scoring,
      and an **availability-aware** score (factor in current allocations).
- [ ] **Q4** Add capacity to `Person` (target hours/FTE) and surface
      over-allocation warnings on assignment and the dashboard.
- [ ] Streamline the assignment UX: assign directly from the match list with a
      one-click "assign N hours," with capacity feedback inline.
- [ ] Reporting: per-project staffing health, per-person utilization, skill-gap
      rollups across the org.

**Done when:** a manager can go from "I need a project staffed" to a defensible
assignment in a few clicks, with capacity respected.

### Phase 3 — Differentiate with AI (target: ongoing)

Goal: lean into the unique AI workflow bet once reliability is solid.

- [ ] Harden + finish the workflow builder: implement parallel/mixed routing
      (**Q2**) or remove it from the model; build the `document_upload` resume UI
      (**Q3**) or drop the step type.
- [ ] AI-assisted staffing: have the chat assistant propose assignments from the
      match data and explain its reasoning (tools are already wired).
- [ ] Auto-enrich documents on upload (summary, key points, tags) with the
      hardened, error-aware executor.
- [ ] Improve resume parsing quality and add a manual-correction step.

---

## 5. Testing strategy (Phase 1 detail)

Priority order — test what has broken or is load-bearing:

1. **Forms/creation:** project, task (skills round-trip), milestone, deliverable,
   document upload, person edit.
2. **Matching:** `compute_*` produce expected Match/TaskMatch rows; score bounds.
3. **Workflow engine:** start → AI step (stubbed LLM) → approval task created →
   approve advances → completion; rejection fails a required step.
4. **Auth:** anonymous `/` redirects to login; post-login lands on dashboard.
5. **Regression guards:** `manage.py check` and `makemigrations --check` in CI.

Use a stubbed LLM (dependency-inject `get_llm_executor`) so tests never hit the
real API — the audit already proved this pattern works.

---

## 6. Architecture notes / tech debt

- **Two LLM stacks coexist:** `litellm`/custom executor for batch + workflow
  steps, `pydantic-ai` for the chat agent. Fine, but document which is canonical.
- **List-as-JSON-in-TextField** pattern (skills, keywords) predates Django's
  native `JSONField` (used in newer workflow models). Not urgent; unify opportunistically.
- **Legacy template classes** (`text-dark`, `bg-light`, Bootstrap-4 `badge-*`)
  are patched via theme overrides; clean up as templates are touched.
- **Dev vs prod settings** select via `DATABASE_URL`/`DJANGO_ENVIRONMENT`
  (`manage.py`, `wsgi.py`). Keep the two in sync when adding settings.

---

## 7. Success metrics

Track these to know whether the platform is delivering impact:

- **Adoption:** weekly active users; # projects actively staffed via the tool.
- **Core value:** time from "project created" to "fully staffed"; % assignments
  made from match suggestions; org-wide skill-gap count trend.
- **Reliability:** AI step success rate; workflow completion rate; prod error rate (Sentry).
- **Cost:** AI tokens/spend per active project (guard against runaway usage).

---

## 8. Immediate next actions

1. Commit the pending `production_settings.py` change.
2. Add S3 media storage + email add-on (Phase 0 B1/B2).
3. Verify AI live from a real network (Phase 0 B3).
4. `git push heroku main` and smoke-test on prod.
5. Begin the pytest suite (Phase 1 R2) — start with the create flows and the engine.
