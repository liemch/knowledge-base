---
stack: python
language: python
display: Python (FastAPI / Flask / Django REST)
---

# Stack profile — Python (FastAPI / Flask / Django REST)

> Read by the repo-local dev skills (`/add-feature`, `/update-feature`, `/implement-req`, `/verify`).
> Stack specifics for a Python web service; canonical flow lives in `_templates/repo-skills/`.
> Code is the source of truth — fix this profile if it drifts.

<!-- BEGIN: repo-specifics -->
- **Build/install:** `pip install -e .` (or `pip install -r requirements.txt`)
- **Test:** `pytest -q`
- **Lint:** `ruff check .` (or `flake8`)
- (auto-filled by `gen-repo-skills.py` from `pyproject.toml` / `requirements.txt` + detected framework)
<!-- END: repo-specifics -->

## Verify (run before declaring a change done)

```bash
ruff check . && pytest -q
```

## Layout

| Concern | Where |
|---------|-------|
| HTTP endpoints | FastAPI `@router.get/post` / Flask `@app.route` / DRF `ViewSet` + `urls.py` |
| Routers/blueprints | `app/api/**`, `app/routers/**`, `**/views.py`, `**/urls.py` |
| Business logic | `app/services/**`, `app/domain/**` |
| Persistence | `app/models/**` (SQLAlchemy/ORM), `app/db/**`, migrations (`alembic/`) |
| Schemas/DTO | Pydantic `app/schemas/**` (FastAPI) / DRF serializers |
| Tests | `tests/**/test_*.py` (pytest) |

## Conventions

- Framework set in repo-specifics (`fastapi` | `flask` | `django-rest`). Routing differs per framework.
- Type hints + Pydantic/serializer validation at the boundary; services hold logic.
- Dependency injection via FastAPI `Depends` / explicit wiring.

## How to add an endpoint / feature

1. Add the route in the router/blueprint/viewset; bind to a service function.
2. Add request/response schema (Pydantic / serializer) and the service logic.
3. If it touches data: add the ORM model + migration.
4. Add `tests/test_<feature>.py` — happy path + one validation/error case.
5. `ruff check . && pytest -q`.

## Where tests go

`tests/` mirroring the package; `test_*.py`; pytest fixtures in `conftest.py`.
