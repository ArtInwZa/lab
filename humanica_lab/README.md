# humanica_lab

A local copy of the Kubernetes and Airflow part of the Humanica project.
Airflow starts one pipeline pod per tenant. Each pod loads that tenant's data into its own Postgres database, and then an insight job checks the new data.
The data is mock data. There is no MS SQL Server, Cube, dbt, or AI advisor here.

The design and the reasons for each choice are in `../docs/superpowers/specs/2026-11-13-humanica-lab-design.md`.

## The big picture

```text
LAPTOP                                    KIND CLUSTER "humanica"
──────                                    ─────────────────────────────────────────────────────────────────

services/pipeline ─ docker build ─► humanica-pipeline:0.1.0 ─┐
airflow/dags      ─ docker build ─► humanica-airflow:0.1.0  ─┤ kind load
                                                             ▼
helm install ──────────► namespace airflow
                         ┌──────────────────────────────────────────────────────────────┐
                         │ scheduler ── reads tenant list ──────────────┐               │
                         │ api-server (UI)                               │               │
                         │ dag-processor                                 │               │
                         └──────┬────────────────────────────────────────┼───────────────┘
                                │ starts pods (RoleBinding)              │
kubectl apply -k ──────► namespace humanica-pipeline                     │
                         ┌───────────────────────────────────────┐      │
make onboard ──────────► │ Job onboard-tenant-<code>             │      │
                         │ pod run_pipeline     (tenant acme)    │      │
                         │ pod generate_insights (tenant acme)   │      │
                         │ pod run_pipeline     (tenant globex)  │      │
                         └──────────────┬────────────────────────┘      │
                                        │ writes                         │ reads
                         namespace humanica-data                         ▼
                         ┌────────────────────────────────────────────────────────────┐
                         │ StatefulSet postgres-0 + volume                            │
                         │   airflow        Airflow state                             │
                         │   platform       table tenants (the tenant registry)      │
                         │   tenant_acme    attendance, payroll, insight_cards        │
                         │   tenant_globex  attendance, payroll, insight_cards        │
                         └────────────────────────────────────────────────────────────┘
```

## One DAG run, step by step

```text
humanica_operational_daily   (02:00 every day, loads yesterday)
│
├─ list_active_tenants          SELECT tenant_code FROM platform.tenants WHERE is_active
│                               → ["acme", "globex"]
│
└─ tenant  (mapped task group: one copy per tenant, at most 2 pods at a time: pool tenant_pipeline)
   ├─ pipeline_arguments        builds ["run", "--tenant", "acme", "--dataset", "operational", "--business-date", ...]
   ├─ run_pipeline              pod: mock extract ► summarize ► checks ► staging table ► publish
   ├─ insight_arguments
   └─ generate_insights         pod: compare with the last 7 days ► insight_cards
                                runs only if run_pipeline of the same tenant succeeded
```

`humanica_financial_monthly` is the same flow. It runs on day 1 of each month and loads the payroll of the month before.

## How the parts connect

| You write | It becomes | It runs as |
| --- | --- | --- |
| `services/pipeline/` | image `humanica-pipeline` | a short pod for each tenant and task, and the onboarding Job |
| `airflow/dags/` | image `humanica-airflow` | the scheduler, the api-server, and the dag-processor |
| `deploy/helm/airflow-values.yaml` | Helm chart settings | the Airflow pods, services, and their ServiceAccounts |
| `deploy/k8s/base/` | Kustomize base | namespaces, Postgres, RBAC, log volume |
| `deploy/k8s/overlays/local/` | Kustomize overlay | the base, made small for a laptop |
| `deploy/k8s/jobs/onboard-tenant.yaml` | a Job template | one Job for each new tenant |
| `.env` | Kubernetes Secrets (`make secrets`) | passwords as environment variables in the pods |

## Folder layout

```text
humanica_lab/
├── Makefile                  every command, in order (make help)
├── .env.example              copy to .env, then set the passwords
├── services/pipeline/        the Python ETL service
│   ├── humanica_pipeline/
│   │   ├── cli.py            entry point: run, generate-insights, onboard-tenant
│   │   ├── pipelines.py      the steps of one run, in order
│   │   ├── operational.py    mock attendance, summary, checks
│   │   ├── financial.py      mock payroll, summary, checks (0.1% tolerance)
│   │   ├── publish.py        safe publish: staging table, checks, then replace in one transaction
│   │   ├── insights.py       insight rules and the insight_cards table
│   │   ├── onboarding.py     create tenant database and tables, register the tenant
│   │   ├── schema.py         tenant table definitions
│   │   ├── tenants.py        tenant code rules and database names
│   │   ├── settings.py       settings.yaml plus PIPELINE_* environment variables
│   │   └── models.py         Pydantic models
│   ├── tests/
│   ├── settings.yaml
│   └── Dockerfile            two stages: builder and runtime
├── airflow/
│   ├── dags/
│   │   ├── operational_daily.py
│   │   ├── financial_monthly.py
│   │   └── humanica/         shared DAG code: factory.py, pod.py, settings.py
│   ├── tests/test_dags.py    runs inside the Airflow image (make test-dags)
│   └── Dockerfile
├── deploy/
│   ├── kind/cluster.yaml
│   ├── helm/airflow-values.yaml
│   └── k8s/
│       ├── base/             namespaces, rbac, postgres (StatefulSet, Service, init script), log volume
│       ├── overlays/local/   small sizes for kind
│       └── jobs/             onboard-tenant Job template
├── basics/                   the earlier lessons 01 to 06 (Pod to CronJob)
└── archive/                  the first version of the Airflow lab
```

## Run it

You need Docker, `kind`, `kubectl`, `helm`, and `uv`.

```bash
cp .env.example .env          # then change the passwords
make test                     # pipeline tests and DAG tests, no cluster needed
make cluster images           # create the cluster, build and load the images
make secrets deploy           # secrets, namespaces, Postgres, RBAC
make airflow                  # Airflow with Helm, plus the tenant pool
make onboard TENANT=acme NAME="Acme Co"
make onboard TENANT=globex NAME="Globex TH"
make backfill                 # 10 past days and 4 past months
make data TENANT=acme         # see the data and the insight cards
make ui                       # http://localhost:8081, login admin / admin
```

While a run is active, watch the pods come and go:

```bash
kubectl get pods -n humanica-pipeline -w
```

## Things to try

1. Onboard a third tenant, then trigger the daily DAG. The new tenant gets a pod without a change to the DAG.
2. Set `POOL_SLOTS=1` with `make pool POOL_SLOTS=1`, and trigger again. The tenant pods now run one after the other.
3. Break one tenant: `kubectl exec -n humanica-data postgres-0 -- psql -U postgres -c "ALTER DATABASE tenant_globex ALLOW_CONNECTIONS false"`. Trigger the DAG. `globex` fails, and `acme` still succeeds. Undo it with `ALLOW_CONNECTIONS true`.
4. Run `make test-database`. It shows that a failed publish keeps the old data.
5. Delete the Postgres pod: `kubectl delete pod -n humanica-data postgres-0`. The StatefulSet makes it again, with the same volume and the same data.

## Clean up

```bash
make down    # deletes the cluster and all data in it
```
