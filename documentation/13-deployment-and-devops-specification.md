# 13 — Deployment and DevOps Specification

- **Project:** PharmaGuard AI
- **Document ID:** PG-DOC-13
- **Version:** 1.0
- **Status:** Phase 0 Baseline
- **Last Updated:** 2026-12-14

---

## 1. Verified Local Development Environment

Verified on target workstation during Phase 0:
- **OS:** Windows 11 (PowerShell)
- **Hardware:** Intel Core i5-12450HX, **NVIDIA GeForce RTX 2050 (4096 MiB VRAM)**, **12 GB RAM**
- **Installed Runtimes Found:**
  - `Python 3.13.17`
  - `Node.js v26.14.0`
  - `Git 2.56.1.windows.2`
  - `PostgreSQL 17` (`C:\Program Files\PostgreSQL\17\bin\psql.exe`)
- **Action Needed in Phase 1:**
  - Verify `pgvector` extension availability for local PostgreSQL 17 (or install Docker Desktop so `docker compose` can run `pgvector/pgvector:pg17` reproducibly; `docker` was not found on PATH during Phase 0 check).
  - Create project-isolated Python virtual environment (`.venv/`) and Node lockfile (`package-lock.json`).

---

## 2. Environment Architecture (Local-First → Containerized)

### 2.1 Local Development Mode (Phases 1–10)
- **Database:** PostgreSQL 17 with `pgvector` (`localhost:5432`, dedicated `pharmaguard_dev` and `pharmaguard_test` databases).
- **Backend:** `uvicorn app.main:app --reload` (`http://127.0.0.1:8000`).
- **Frontend:** Vite React dev server (`http://127.0.0.1:5173`) proxying `/api` to FastAPI.
- **Storage:** Local filesystem under `datasets/raw/` and `datasets/uploads/` via `StorageBackend`.

### 2.2 Containerized Staging / Production Mode (Phase 11)
Defined in `deployment/docker/`:
- `frontend` (Nginx serving built React static bundle + reverse proxy `/api` → `backend`)
- `backend` (FastAPI + Gunicorn/Uvicorn workers, non-root user)
- `db` (`pgvector/pgvector:pg17` with named persistent volume)
- `object_store` (Optional MinIO S3-compatible service for staging)
- TLS termination at reverse proxy (Caddy/Nginx/Cloud LB) in staging/production.

---

## 3. Configuration & Secrets Discipline

- All runtime config injected via environment variables (`.env` locally, gitignored; `.env.example` committed with safe placeholders only).
- Required variables planned:
  - `APP_ENV`, `SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`
  - `DATABASE_URL`, `TEST_DATABASE_URL`
  - `STORAGE_BACKEND` (`local` | `s3`), `LOCAL_STORAGE_PATH`
  - `OPENFDA_API_KEY` (optional), `NCBI_API_KEY` (optional), `LLM_PROVIDER`, `LLM_API_KEY` (optional for RAG Phase 9)
  - `EMBEDDING_MODEL_NAME`, `EMBEDDING_DEVICE` (`cpu` | `cuda`)

---

## 4. CI/CD Pipeline (`.github/workflows/`)

Every push/PR triggers automated checks:
1. **Backend Lint & Type Check:** `ruff check`, `ruff format --check`, `mypy` (or `pyright`).
2. **Backend Tests:** `pytest` (unit + integration against `pgvector` service container).
3. **Frontend Lint, Type & Unit Tests:** `eslint`, `tsc --noEmit`, `vitest run`.
4. **Security & Hygiene:** `pip-audit`, `npm audit --audit-level=high`, secret-pattern check, `.env` commit guard.
5. **Container Build Verification (Phase 11):** `docker compose build` + smoke test (`/health`, `/ready`).

---

## 5. Observability, Backups & Recovery

- **Structured Logging:** JSON logs with `timestamp`, `level`, `request_id`, `user_id` (no secrets or raw passwords), and `pipeline_run_id`.
- **Health Endpoints:** `/health` (process alive) and `/ready` (DB + `pgvector` query OK).
- **Backup & Restore:** `scripts/backup_db.ps1` / `.sh` using `pg_dump -Fc` + raw storage checksum manifest; tested restore drill required as a Phase 11 gate.
