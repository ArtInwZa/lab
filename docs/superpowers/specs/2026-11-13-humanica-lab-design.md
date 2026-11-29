# humanica_lab: design

Date: 2026-11-13. Status: approved by Art ("start from scratch, follow best practice"), built.

## Intent

Art joins the Humanica project on 2026-11-16. The real project runs data pipelines with Airflow on Kubernetes (AWS EKS and Huawei CCE).
This lab copies the Kubernetes and Airflow part of that project on a local `kind` cluster.
The goal is to learn how the parts connect and work, in a folder layout that follows common practice for a real project.

Source of the requirements: Granola notes of the internal kick-off (2026-11-10), the Workplaze soft kick-off (2026-11-12), and the daily check-in (2026-11-13).

## Goals

- Rename `kubernetes/` to `humanica_lab/` and give it a new project layout.
- Copy these Humanica requirements:
  - Many tenants. Each tenant has its own database. One Airflow run fans out to one pod per tenant.
  - A pool limits how many tenant pods run at the same time (real project: about 10 of about 100 tenants).
  - Two schedules: operational data daily, financial data monthly.
  - If a run fails, the previous data stays. Bad data is never published.
  - An insight job runs after each ETL run.
  - One command onboards a new tenant.
- Show common practice: one image per service, Kustomize base and overlay, Helm for Airflow, separate namespaces, a ServiceAccount with RBAC (role-based access control) for pipeline pods, a StatefulSet for Postgres, secrets outside git, DAG tests, and one Makefile as the entry point for every command.

## Non-goals

- No MS SQL Server source. The pipeline makes mock data.
- No Cube, dbt, Redis, Langfuse, AI advisor, dashboard server, or frontend.
- No Prometheus, Grafana, or Jaeger.
- No CI/CD, no image registry, no real EKS or CCE deployment.
- No `KubernetesExecutor`.

## Anti-goals

- The lab fails if the structure is so abstract that the connections between the parts are hard to follow. Each file has one job, and the README shows how they connect.
- The lab fails if it does not run on this laptop (Docker limit: 7.7 GB of memory, 12 CPUs).

## Approaches

| Option | What | Trade-off |
| --- | --- | --- |
| A. Extend the current lab | Grow the attendance pipeline and DAG in place. | Keeps working code. Keeps the flat lab layout. |
| B. A plus `KubernetesExecutor` | Every Airflow task runs as its own pod. | More Kubernetes to learn. More pods and memory. |
| C. New layout (chosen) | Start again with a project layout that follows common practice. | More work. Art chose it to see the structure of a real project. |

## Architecture

```text
kind cluster "humanica"
├── namespace airflow             Airflow (Helm chart): api-server, scheduler, dag-processor
│     DAG operational_daily  02:00 every day
│     DAG financial_monthly  03:00 on day 1 of each month
│       list_tenants ──► run_pipeline[tenant] ──► generate_insights[tenant]
│                        (pool "tenant_pipeline", 2 slots)
│                        each task = KubernetesPodOperator ──┐
├── namespace humanica-pipeline                              ▼
│     ServiceAccount + Role       pod: humanica-pipeline image (one pod per tenant per task)
│     Job onboard-tenant          creates a tenant database and registers it
└── namespace humanica-data
      StatefulSet postgres + PVC
        database airflow          Airflow state
        database platform         table tenants (the tenant registry)
        database tenant_<code>    one per tenant: tables and insight cards
```

## Components

### Pipeline service (`services/pipeline/`)

- Python 3.13, `uv`, src layout: package `humanica_pipeline`.
- One image. One CLI with subcommands:
  - `run-operational --tenant <code> --work-date <date>`: mock daily attendance, summarized per department.
  - `run-financial --tenant <code> --period <YYYY-MM>`: mock monthly payroll cost per department.
  - `generate-insights --tenant <code> --dataset operational --work-date <date>` or `--dataset financial --period <YYYY-MM>`: applies the rule for that dataset, writes rows to `insight_cards`.
  - `onboard-tenant --tenant <code> --name <display name>`: creates the database `tenant_<code>`, its tables, and the registry row.
- Safe publish (builder call): the live table keeps history, so a full table swap does not fit. The pipeline writes the new date or period to a staging table and runs the checks. Then, in one transaction, it deletes that date or period from the live table and inserts it from staging. If a check fails, the live table does not change.
- Insight rules (builder call), one per dataset. The card has a title, evidence, and detail.
  - Operational: the attendance rate of a department drops more than 10 points under its 7-day average.
  - Financial: the payroll cost of a department goes up more than 15% from the previous month.
- Mock data (builder call): the mock generator has a fixed, repeatable drop for one department on one weekday, so a card appears after a backfill.
- History for the first run (builder call): `make backfill` runs the operational DAG for the last 8 days with the Airflow backfill command. This shows how Airflow backfill works, and it gives the insight rule enough history.
- Settings come from a settings file plus environment variables. The database password comes from a Kubernetes Secret.
- Tests with pytest: transform, checks, and insight rule logic. A test for the swap runs only when a database is available.

### Airflow (`airflow/`)

- Official Helm chart, `LocalExecutor`, our image with the DAGs baked in.
- `dags/humanica/` holds shared code: a factory that builds the two DAGs, and one function that builds the pod for a task. The two DAG files call the factory.
- `list_tenants` reads the active rows of `platform.tenants` with an Airflow connection. Dynamic task mapping (`.expand`) makes one task for each tenant.
- The pool `tenant_pipeline` has 2 slots in the lab. Its size is a setting.
- Pipeline pods run in namespace `humanica-pipeline` with their own ServiceAccount. Airflow gets a Role in that namespace to start and watch pods.
- A failed tenant does not stop the other tenants. `generate_insights` runs only for a tenant whose pipeline succeeded.
- Tests: a DagBag test that all DAGs import without errors and have the expected tasks.

### Deployment (`deploy/`)

- `deploy/kind/cluster.yaml`: a new cluster named `humanica`. The Airflow UI opens with `make ui` (a port-forward), so the cluster needs no port mapping. The `lab` cluster is stopped, not deleted, to free memory.
- Airflow `parallelism` is 4, and the scheduler limit is 2 GiB. With the default parallelism of 32, the first backfill made the scheduler use more than its memory limit (OOMKilled).
- `deploy/k8s/base/`: namespaces, Postgres StatefulSet and Service, RBAC, PVC for Airflow logs, the onboarding Job template.
- `deploy/k8s/overlays/local/`: settings for kind. A README in `overlays/` says what an `eks` or `cce` overlay would change. These overlays are not built.
- `deploy/helm/airflow-values.yaml`: settings for the Airflow chart.
- Secrets: `make secrets` creates them with `kubectl` from values in a `.env` file. The `.env` file is in `.gitignore`. A `.env.example` file is committed.

### Makefile

One target for each step, in order: `cluster`, `images`, `secrets`, `deploy`, `airflow`, `onboard TENANT=<code>`, `backfill`, `trigger`, `test`, `down`.

## Folder layout

```text
humanica_lab/
├── README.md                 the big picture, a diagram, and the run steps
├── Makefile
├── .env.example
├── services/pipeline/        pyproject.toml, Dockerfile, src/humanica_pipeline/, tests/
├── airflow/                  Dockerfile, dags/, dags/humanica/, tests/
├── deploy/
│   ├── kind/cluster.yaml
│   ├── helm/airflow-values.yaml
│   └── k8s/base/, k8s/overlays/local/
├── docs/                     how a run flows, how to onboard a tenant, what to change for EKS or CCE
└── basics/                   the existing lessons 01 to 06, moved here unchanged
```

## Existing content

- `kubernetes/01-*.yaml` to `06-*.yaml` and their README move to `humanica_lab/basics/` unchanged.
- The whole `kubernetes/` folder moves to `humanica_lab/`. `kubernetes/airflow-pipeline/` moves to `humanica_lab/archive/airflow-pipeline-v1/` unchanged. When the new lab runs, Art decides if it is deleted.
- `.pytest_cache/`, `.ruff_cache/`, and `.omc/` are added to `.gitignore`.
- Nothing is committed without Art's approval.

## Left to the builder

- Exact table columns, mock data rates, and log messages.
- Versions: start from what the current lab uses (Airflow 3.2.2, chart 1.22.0, Python 3.13) unless a newer version is needed.
- Resource requests and limits, under the 7.7 GB Docker limit.
