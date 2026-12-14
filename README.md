# PharmaGuard AI

**Pharmaceutical Safety & Clinical Intelligence Platform**  
*Independent, research-oriented full-stack AI, biomedical NLP, pharmacovigilance analytics, relational knowledge graph, and evidence-grounded RAG platform.*

> **Important Intended-Use & Safety Notice**  
> PharmaGuard AI is a **research and analytical decision-support prototype**, **not** a medical device, diagnostic system, prescribing tool, or validated regulatory pharmacovigilance system. It must never recommend starting, stopping, or changing any medication. Statistical signals (`PRR`, `ROR`) derived from spontaneous adverse-event reports (`openFDA`/`FAERS`) reflect reporting patterns only and do **not** establish causality, incidence, or prevalence.

---

## Table of Contents

1. [Platform Highlights & Screenshots](#1-platform-highlights--screenshots)
2. [Complete Installation & Local Setup](#2-complete-installation--local-setup)
3. [Data Acquisition & ETL Workflow](#3-data-acquisition--etl-workflow)
4. [How to Use PharmaGuard AI (12-Module Dashboard Guide)](#4-how-to-use-pharmaguard-ai-12-module-dashboard-guide)
5. [Docker Deployment & Backup / Restore](#5-docker-deployment--backup--restore)
6. [Testing & Verification](#6-testing--verification)
7. [Architecture & Specification Index](#7-architecture--specification-index)

---

## 1. Platform Highlights & Screenshots

PharmaGuard AI defaults to a **clean Light Theme** (with a one-click **Dark Theme** toggle in the header) and enforces server-side Role-Based Access Control (`admin`, `researcher`, `analyst`, `viewer`).

### Research Workspace Overview
Live API health/readiness probes, deduplicated safety report counts, dataset catalogue provenance progress, and recent ETL pipeline runs.

![Research Workspace Overview](documentation/screenshots/overview.png)

### Statistical Signal Detection (`PRR` & `ROR`)
Transparent `2×2` contingency tables (`a / b / c / d`), Wald 95% confidence intervals, zero-cell guards, and threshold badges (`Threshold Met` vs. `Below Threshold`).

![Signal Detection PRR and ROR](documentation/screenshots/signal-detection.png)

### Relational Knowledge Graph
Interactive radial relationship map centered on a normalized RxNorm medicine or adverse event, with explicit provenance separating curated `SIDER` data from NLP-extracted candidates.

![Knowledge Graph Radial Map](documentation/screenshots/knowledge-graph.png)

### AI Research Assistant (Evidence-Grounded RAG)
Upload authorized `PDF`, `TXT`, or `Markdown` research briefs with strict **Private vs. Shared ACL isolation** and receive answers grounded exclusively in verified page-level citations.

![AI Research Assistant RAG](documentation/screenshots/rag-assistant.png)

### Administration, User Provisioning & Audit Logs
New user accounts are provisioned securely by administrators (no unverified public self-registration), with immutable audit logging of logins, uploads, RAG queries, NLP reviews, and user creation events.

![Administration User Management and Audit Logs](documentation/screenshots/administration-user-management.png)

---

## 2. Complete Installation & Local Setup

> **Note for Windows 11 Environments:** If Windows Application Control blocks unsigned `.exe` wrappers (`alembic.exe`) or native `.node` addons, invoke Python modules directly (`python.exe -m alembic`) and install frontend dependencies cleanly (`frontend/package.json` uses `@rollup/wasm-node` and pure-JS Tailwind CSS v3).

### Prerequisites

- **Git** (`git`)
- **Python 3.13+**
- **Node.js 22+** and **npm**
- **PostgreSQL 17 with `pgvector`** *(recommended for production/staging)*, or **SQLite** *(zero-setup option for local development)*

### Step 1: Clone the Repository & Configure Environment

```powershell
git clone https://github.com/rohit-13codes/PharmaGuard-AI.git
cd "PharmaGuard-AI"
Copy-Item .env.example .env
```

Edit `.env` to set a strong `SECRET_KEY` and choose your database:
- **PostgreSQL:** Keep `DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/pharmaguard_dev`
- **Quick SQLite Dev:** Set `DATABASE_URL=sqlite:///D:/path/to/PharmaGuard-AI/backend/pharmaguard_dev.db`

### Step 2: Create Python Virtual Environment & Install Backend Dependencies

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
cd ..
```

### Step 3: Run Database Migrations, Seed Roles & Bootstrap Admin

```powershell
# 1. Apply Alembic schema migrations (0001 -> 0003)
cd database
$env:DATABASE_URL = "sqlite:///../backend/pharmaguard_dev.db"
..\backend\.venv\Scripts\python.exe -m alembic upgrade head

# 2. Seed RBAC roles and create your first Admin account
cd ..\backend
.\.venv\Scripts\python.exe app\cli.py --db-url "sqlite:///./pharmaguard_dev.db" seed-roles
.\.venv\Scripts\python.exe app\cli.py --db-url "sqlite:///./pharmaguard_dev.db" bootstrap-admin `
  --email "admin@pharmaguard.local" --password "<ChooseAStrongPassword>"
cd ..
```

### Step 4: Install Frontend Dependencies

```powershell
cd frontend
npm install
cd ..
```

### Step 5: Launch Backend & Frontend Servers

Use the included PowerShell startup script (defaults to SQLite dev DB, backend port `8010`, frontend port `5173`):

```powershell
.\scripts\start_dev.ps1 -DbUrl "sqlite:///./pharmaguard_dev.db"
```

- **Frontend Dashboard:** `http://127.0.0.1:5173/`
- **Backend OpenAPI Docs:** `http://127.0.0.1:8010/docs`
- **Health & Readiness:** `http://127.0.0.1:8010/health` and `http://127.0.0.1:8010/ready`

*(If you run backend and frontend manually in separate terminals, launch `uvicorn app.main:app --host 127.0.0.1 --port 8010` from `backend/` and set `$env:VITE_API_TARGET="http://127.0.0.1:8010"` before `npm run dev` in `frontend/`.)*

---

## 3. Data Acquisition & ETL Workflow

PharmaGuard AI ingests datasets exclusively from **official public REST APIs and bulk downloads**, storing immutable raw payloads with **SHA-256 checksums** under `datasets/raw/` before running idempotent ETL into the relational database.

From the repository root:

```powershell
$env:PYTHONPATH = "."

# Inspect all 10 registered dataset sources (openFDA, RxNorm, PubMed, SIDER, ClinicalTrials.gov, DailyMed, etc.)
.\backend\.venv\Scripts\python.exe -m data_engineering.cli list

# Ingest sample records from RxNorm, openFDA, PubMed, and ClinicalTrials.gov
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest rxnorm --query "ibuprofen,metformin"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest openfda --limit 25 --max-pages 1
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest pubmed --query "ibuprofen gastrointestinal bleeding" --max-results 5
.\backend\.venv\Scripts\python.exe -m data_engineering.cli ingest clinicaltrials --query "ibuprofen" --page-size 5

# Run idempotent ETL to normalize and validate raw snapshots into your database
# (Replace <run_id> with the folder created under datasets\raw\<source>\)
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl rxnorm --raw-run-dir "datasets\raw\rxnorm\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl openfda --raw-run-dir "datasets\raw\openfda\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl pubmed --raw-run-dir "datasets\raw\pubmed\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
.\backend\.venv\Scripts\python.exe -m data_engineering.cli etl clinicaltrials --raw-run-dir "datasets\raw\clinicaltrials\<run_id>" --db-url "sqlite:///./backend/pharmaguard_dev.db"
```

---

## 4. How to Use PharmaGuard AI (12-Module Dashboard Guide)

1. **Sign In & Account Provisioning:**
   - Open `http://127.0.0.1:5173/` and sign in with your bootstrapped admin credentials (or an account created by an admin).
   - **Adding New Users:** Public self-registration is intentionally disabled. Admins open **Administration** in the left navigation bar, submit a user's email, password, and role (`admin`, `researcher`, `analyst`, or `viewer`), or call `POST /api/v1/admin/users`.
   - Use **Dark Theme / Light Theme** in the top bar at any time to switch appearance.

2. **Explore the 12 Workspace Modules:**
   - **Overview:** Monitor `/health` & `/ready` probes, ingested dataset progress, and recent ETL run history.
   - **Drug Explorer:** Search normalized medicines mapped to official `RxNorm` (`RxCUI`) concepts and inspect safety profiles.
   - **Safety Intelligence:** Filter deduplicated adverse-event reports by medicine, reaction, seriousness, and source provenance.
   - **Signal Detection:** Run `PRR` and `ROR` disproportionality scans with configurable minimum case counts (`a`) and thresholds.
   - **Clinical Research:** Browse `PubMed` literature (with BibTeX export) and `ClinicalTrials.gov` studies (separating registered protocols from posted results).
   - **Drug Interactions:** Check pairwise interaction evidence and `SIDER`-curated side-effect records without mixing unreviewed NLP candidates.
   - **Biomedical NLP:** Run baseline entity/relation extraction on biomedical abstracts, review held-out evaluation metrics (`Entity F1` / `Relation F1`), and approve or reject candidate assertions.
   - **AI Research Assistant:** Upload `PDF`/`TXT`/`MD` briefs with **Private** or **Shared** visibility and ask questions answered strictly with clickable page-level citations.
   - **Knowledge Graph:** Inspect radial subgraphs centered on a medicine or adverse event, with clear edge-provenance classification.
   - **Analytics:** Review reporting distributions and high-level safety trend summaries.
   - **Dataset Manager:** Inspect all 10 dataset sources, licensing terms, limitations, and immutable ingestion run records.
   - **Administration:** Manage users/roles and audit recent platform actions (`user.login`, `rag.query`, `rag.document.upload`, `nlp.review`, `admin.user.created`).

---

## 5. Docker Deployment & Backup / Restore

### Containerized Stack (PostgreSQL + pgvector + Backend + Nginx Frontend)

> **Note:** Requires Docker Desktop / Docker Engine with Compose. GitHub hosts the source code and CI workflows; full-stack hosting requires running this container stack or an equivalent cloud server (static GitHub Pages cannot host the FastAPI backend or database).

```powershell
# 1. Configure production environment variables
Copy-Item deployment\configurations\.env.prod.example deployment\docker\.env
# Edit deployment\docker\.env to set strong POSTGRES_PASSWORD and SECRET_KEY

# 2. Build and start containers
cd deployment\docker
docker compose up --build -d

# 3. Apply migrations inside the running backend container
docker compose exec backend sh -c "cd /app/database && alembic upgrade head"
```

### Automated SHA-256 Backup & Restore Drill

```powershell
# Run end-to-end backup, SHA-256 checksum verification, and restore drill
.\scripts\backup_and_restore_drill.ps1 -Mode drill

# Manual SQLite backup and restore
.\scripts\backup_and_restore_drill.ps1 -Mode backup -SqlitePath "backend\pharmaguard_dev.db" -BackupDir "backups\manual"
.\scripts\backup_and_restore_drill.ps1 -Mode restore -BackupDir "backups\manual" -RestoreTargetPath "backend\pharmaguard_restored.db"
```

---

## 6. Testing & Verification

```powershell
# Python linting across all packages
.\backend\.venv\Scripts\python.exe -m ruff check backend data_engineering database machine_learning knowledge_graph rag_engine

# Package test suites
.\backend\.venv\Scripts\python.exe -m pytest backend\tests --basetemp=.pytest_tmp_b
.\backend\.venv\Scripts\python.exe -m pytest data_engineering\tests --basetemp=.pytest_tmp_de
.\backend\.venv\Scripts\python.exe -m pytest machine_learning\tests --basetemp=.pytest_tmp_ml
.\backend\.venv\Scripts\python.exe -m pytest knowledge_graph\tests --basetemp=.pytest_tmp_kg
.\backend\.venv\Scripts\python.exe -m pytest rag_engine\tests --basetemp=.pytest_tmp_rag

# Frontend TypeScript check, Vitest unit tests, and production Vite bundle
cd frontend
npx tsc -b
npx vitest run
npm run build
```

---

## 7. Architecture & Specification Index

- **Modular Monolith:** `React + TypeScript + Tailwind CSS` frontend (`frontend/`), `FastAPI + Python 3.13` backend (`backend/`), `PostgreSQL 17 + pgvector` schema & migrations (`database/`), batch ingestion & ETL (`data_engineering/`), disproportionality & baseline NLP (`machine_learning/`), relational KG (`knowledge_graph/`), and grounded RAG (`rag_engine/`).
- **Phase 0 Architecture Decisions (see [02-software-architecture-document.md](documentation/02-software-architecture-document.md)):**
  - **ADR-001:** PostgreSQL relational graph model for Release 1 (`knowledge_graph/`).
  - **ADR-002:** Small custom project-owned Python RAG pipeline (`rag_engine/`).
  - **ADR-003:** Hardware-fit lightweight 384-dim embeddings (CPU / 4 GB VRAM friendly).
  - **ADR-004:** FastAPI request handlers + CLI batch ETL for Release 1.
  - **ADR-005:** Abstract `StorageBackend` (local immutable filesystem in dev, S3-compatible in staging/prod).

| # | Document | File |
| :-: | :--- | :--- |
| **01** | Software Requirements Specification (SRS) | [documentation/01-software-requirements-specification.md](documentation/01-software-requirements-specification.md) |
| **02** | Software Architecture Document (SAD & ADRs) | [documentation/02-software-architecture-document.md](documentation/02-software-architecture-document.md) |
| **03** | Database Design Specification | [documentation/03-database-design.md](documentation/03-database-design.md) |
| **04** | Dataset Acquisition Specification | [documentation/04-dataset-acquisition-specification.md](documentation/04-dataset-acquisition-specification.md) |
| **05** | Data Engineering Specification | [documentation/05-data-engineering-specification.md](documentation/05-data-engineering-specification.md) |
| **06** | Machine Learning & Statistical Signal Specification | [documentation/06-machine-learning-specification.md](documentation/06-machine-learning-specification.md) |
| **07** | Biomedical NLP Specification & Model Card | [documentation/07-biomedical-nlp-specification.md](documentation/07-biomedical-nlp-specification.md) • [Model Card](documentation/nlp-model-and-annotation-card.md) |
| **08** | RAG and Knowledge Graph Specification | [documentation/08-rag-and-knowledge-graph-specification.md](documentation/08-rag-and-knowledge-graph-specification.md) |
| **09** | API Specification | [documentation/09-api-specification.md](documentation/09-api-specification.md) |
| **10** | UI / UX Specification | [documentation/10-ui-ux-specification.md](documentation/10-ui-ux-specification.md) |
| **11** | Security, Privacy, Safety & Regulatory Specification | [documentation/11-security-and-privacy-specification.md](documentation/11-security-and-privacy-specification.md) |
| **12** | Testing and QA Plan | [documentation/12-testing-and-qa-plan.md](documentation/12-testing-and-qa-plan.md) |
| **13** | Deployment and DevOps Specification | [documentation/13-deployment-and-devops-specification.md](documentation/13-deployment-and-devops-specification.md) |
| **14** | Development Roadmap & Governance Plan | [documentation/14-development-roadmap.md](documentation/14-development-roadmap.md) |
| **15** | User & Operations Guide | [documentation/user-and-operations-guide.md](documentation/user-and-operations-guide.md) |
