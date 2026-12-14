# PharmaGuard AI — User & Operations Guide

- **Document ID:** PG-DOC-OPS
- **Version:** 1.0
- **Status:** Phase 11 Release Baseline (Milestone M6)
- **Last Updated:** 2026-12-14

---

## 1. Intended Use & Safety Notice
PharmaGuard AI is a research and analytical decision-support platform. It is **not** a medical device, diagnostic system, or prescribing tool. Statistical disproportionality metrics (`PRR`, `ROR`), spontaneous adverse-event counts, NLP candidate extractions, and RAG summaries do not establish causality or clinical incidence.

---

## 2. Local Development Setup (Windows 11 PowerShell)

### Prerequisites
- Python `3.13` (`backend/.venv` already created)
- Node.js `v22+` / `v26` (`frontend/node_modules` installed with `@rollup/wasm-node` and Tailwind v3 for Windows Application Control compatibility)
- PostgreSQL `17` with `pgvector` (or local SQLite for quick offline validation)

### First-Time Database & Admin Bootstrap
```powershell
cd "D:\ag projects\PharmaGuard AI\database"
$env:DATABASE_URL = "sqlite:///../backend/pharmaguard_dev.db"
..\backend\.venv\Scripts\python.exe -m alembic upgrade head

cd "D:\ag projects\PharmaGuard AI\backend"
.\.venv\Scripts\python.exe app\cli.py --db-url "sqlite:///./pharmaguard_dev.db" seed-roles
.\.venv\Scripts\python.exe app\cli.py --db-url "sqlite:///./pharmaguard_dev.db" bootstrap-admin `
  --email "admin@pharmaguard.local" --password "<StrongAdminPassword>"
```

### Start Local Development Servers
```powershell
.\scripts\start_dev.ps1 -DbUrl "sqlite:///./pharmaguard_dev.db"
```
- Frontend UI: `http://127.0.0.1:5173` (defaults to **Light Theme** with header **Dark Theme** toggle)
- Backend API & OpenAPI Docs: `http://127.0.0.1:8000/docs`

---

## 3. Data Acquisition & ETL CLI
```powershell
cd "D:\ag projects\PharmaGuard AI"
$env:PYTHONPATH = "."

# List dataset catalogue
.\backend\.venv\Scripts\python.exe -m data_engineering.cli list

# Ingest P0/P1 sample into datasets/raw/
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest rxnorm --query "ibuprofen,metformin"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest openfda --limit 25 --max-pages 1

# Load raw runs idempotently into DB
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl rxnorm --raw-run-dir "datasets\raw\rxnorm\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl openfda --raw-run-dir "datasets\raw\openfda\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
```

---

## 4. Containerized Deployment (Docker Compose)
*(Note: Install Docker Desktop on Windows if `docker` is not yet on `PATH`.)*
1. Copy `deployment/configurations/.env.prod.example` to `deployment/docker/.env` and set strong `POSTGRES_PASSWORD` and `SECRET_KEY`.
2. Build and start the stack:
```powershell
cd "D:\ag projects\PharmaGuard AI\deployment\docker"
docker compose up --build -d
```
3. Run migrations inside the `backend` container:
```powershell
docker compose exec backend sh -c "cd /app/database && alembic upgrade head"
```

---

## 5. Backup & Restore Drill
Run the automated SHA-256 verified backup and restore drill:
```powershell
.\scripts\backup_and_restore_drill.ps1 -Mode drill
```
For production SQLite/local backups:
```powershell
.\scripts\backup_and_restore_drill.ps1 -Mode backup -SqlitePath "backend\pharmaguard_dev.db" -BackupDir "backups\2026-12-14"
.\scripts\backup_and_restore_drill.ps1 -Mode restore -BackupDir "backups\2026-12-14" -RestoreTargetPath "backend\pharmaguard_restored.db"
```
