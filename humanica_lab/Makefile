# One entry point for every step. Run `make help` to see the steps in order.

VERSION        ?= 0.1.0
CLUSTER        := humanica
PIPELINE_IMAGE := humanica-pipeline:$(VERSION)
AIRFLOW_IMAGE  := humanica-airflow:$(VERSION)
AIRFLOW_CHART_VERSION := 1.22.0
POOL_SLOTS     ?= 2
TENANT         ?= acme
NAME           ?= $(TENANT)
BACKFILL_DAYS  ?= 10
BACKFILL_MONTHS ?= 3

DATABASE_HOST := postgres.humanica-data.svc.cluster.local
SCHEDULER     := kubectl exec -n airflow sts/airflow-scheduler -c scheduler --
PSQL          := kubectl exec -n humanica-data postgres-0 -- psql -U postgres

-include .env
export

.PHONY: help
help: ## Show the steps
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

# ---- 1. Build and test on the laptop -------------------------------------------------

.PHONY: test
test: test-pipeline test-dags ## Run all tests that need no cluster

.PHONY: test-pipeline
test-pipeline: ## Unit tests, lint, and type check of the pipeline
	cd services/pipeline && uv run pytest -q && uv run ruff check && uv run ruff format --check && uv run ty check

.PHONY: test-dags
test-dags: ## Import and check the DAGs inside the real Airflow image
	docker build --target test --build-arg PIPELINE_IMAGE=$(PIPELINE_IMAGE) -t humanica-airflow:test airflow

# ---- 2. Create the cluster and load the images --------------------------------------

.PHONY: cluster
cluster: ## Create the kind cluster "humanica"
	kind get clusters | grep -qx $(CLUSTER) || kind create cluster --config deploy/kind/cluster.yaml

.PHONY: images
images: ## Build both images and copy them into the cluster
	docker build -t $(PIPELINE_IMAGE) services/pipeline
	docker build --build-arg PIPELINE_IMAGE=$(PIPELINE_IMAGE) -t $(AIRFLOW_IMAGE) airflow
	kind load docker-image $(PIPELINE_IMAGE) $(AIRFLOW_IMAGE) --name $(CLUSTER)

# ---- 3. Secrets, Postgres, and Airflow ----------------------------------------------

.PHONY: secrets
secrets: check-env ## Create the secrets from .env (never stored in git)
	kubectl apply -f deploy/k8s/base/namespaces.yaml
	kubectl create secret generic postgres-credentials -n humanica-data \
	    --from-literal=POSTGRES_PASSWORD=$(POSTGRES_ADMIN_PASSWORD) \
	    --from-literal=AIRFLOW_DATABASE_PASSWORD=$(AIRFLOW_DATABASE_PASSWORD) \
	    --from-literal=PIPELINE_DATABASE_PASSWORD=$(PIPELINE_DATABASE_PASSWORD) \
	    --dry-run=client -o yaml | kubectl apply -f -
	kubectl create secret generic airflow-metadata -n airflow \
	    --from-literal=connection=postgresql+psycopg2://airflow:$(AIRFLOW_DATABASE_PASSWORD)@$(DATABASE_HOST):5432/airflow \
	    --dry-run=client -o yaml | kubectl apply -f -
	kubectl create secret generic airflow-platform-connection -n airflow \
	    --from-literal=uri=postgresql://airflow:$(AIRFLOW_DATABASE_PASSWORD)@$(DATABASE_HOST):5432/platform \
	    --dry-run=client -o yaml | kubectl apply -f -
	kubectl create secret generic pipeline-database -n humanica-pipeline \
	    --from-literal=password=$(PIPELINE_DATABASE_PASSWORD) \
	    --dry-run=client -o yaml | kubectl apply -f -
	kubectl create secret generic postgres-admin -n humanica-pipeline \
	    --from-literal=password=$(POSTGRES_ADMIN_PASSWORD) \
	    --dry-run=client -o yaml | kubectl apply -f -

.PHONY: check-env
check-env:
	@test -f .env || (echo "Copy .env.example to .env and set the passwords first." && exit 1)

.PHONY: deploy
deploy: ## Apply the Kubernetes files (local overlay) and wait for Postgres
	kubectl apply -k deploy/k8s/overlays/local
	kubectl rollout status statefulset/postgres -n humanica-data --timeout=180s

.PHONY: airflow
airflow: ## Install or upgrade Airflow with Helm, then create the tenant pool
	helm repo add apache-airflow https://airflow.apache.org --force-update
	helm upgrade --install airflow apache-airflow/airflow --version $(AIRFLOW_CHART_VERSION) \
	    --namespace airflow -f deploy/helm/airflow-values.yaml \
	    --set images.airflow.tag=$(VERSION) --wait --timeout 15m
	$(MAKE) pool

.PHONY: pool
pool: ## Set the pool that limits how many tenant pods run at the same time
	$(SCHEDULER) airflow pools set tenant_pipeline $(POOL_SLOTS) "Tenant pipeline pods that run at the same time"

# ---- 4. Use it -----------------------------------------------------------------------

.PHONY: onboard
onboard: ## Onboard a tenant: make onboard TENANT=acme NAME="Acme Co"
	sed -e 's|__TENANT__|$(TENANT)|g' -e 's|__NAME__|$(NAME)|g' -e 's|__IMAGE__|$(PIPELINE_IMAGE)|g' \
	    deploy/k8s/jobs/onboard-tenant.yaml | kubectl apply -f -
	kubectl wait --for=condition=complete job/onboard-tenant-$(TENANT) -n humanica-pipeline --timeout=120s
	kubectl logs job/onboard-tenant-$(TENANT) -n humanica-pipeline

.PHONY: unpause
unpause: ## Turn on the schedules of both DAGs
	$(SCHEDULER) airflow dags unpause humanica_operational_daily
	$(SCHEDULER) airflow dags unpause humanica_financial_monthly

.PHONY: backfill
backfill: unpause ## Load past days and months, so the insight rules have history
	$(SCHEDULER) airflow backfill create --dag-id humanica_operational_daily --max-active-runs 1 \
	    --from-date $$(python3 -c "import datetime; print(datetime.date.today() - datetime.timedelta(days=$(BACKFILL_DAYS)))") \
	    --to-date $$(python3 -c "import datetime; print(datetime.date.today())")
	$(SCHEDULER) airflow backfill create --dag-id humanica_financial_monthly --max-active-runs 1 \
	    --from-date $$(python3 -c "import datetime; d = datetime.date.today().replace(day=1); [d := (d - datetime.timedelta(days=1)).replace(day=1) for _ in range($(BACKFILL_MONTHS))]; print(d)") \
	    --to-date $$(python3 -c "import datetime; print(datetime.date.today())")

.PHONY: trigger
trigger: ## Start one run of the daily DAG now
	$(SCHEDULER) airflow dags trigger humanica_operational_daily

.PHONY: ui
ui: ## Open the Airflow UI on http://localhost:8081 (login admin / admin)
	kubectl port-forward -n airflow svc/airflow-api-server 8081:8080

.PHONY: data
data: ## Show the loaded data and the insight cards of a tenant
	$(PSQL) -d tenant_$(TENANT) -c "SELECT work_date, department, headcount, attendance_rate FROM department_daily_attendance ORDER BY work_date DESC, department LIMIT 12;"
	$(PSQL) -d tenant_$(TENANT) -c "SELECT period_month, department, payroll_cost FROM department_monthly_payroll ORDER BY period_month DESC, department;"
	$(PSQL) -d tenant_$(TENANT) -c "SELECT dataset, business_date, title, evidence FROM insight_cards ORDER BY business_date;"

.PHONY: test-database
test-database: ## Test the safe publish against the cluster Postgres
	kubectl port-forward -n humanica-data svc/postgres 5432:5432 >/dev/null & \
	    PORT_FORWARD=$$!; sleep 3; \
	    cd services/pipeline && uv run pytest -q -m database; STATUS=$$?; kill $$PORT_FORWARD; exit $$STATUS

# ---- 5. Clean up ---------------------------------------------------------------------

.PHONY: down
down: ## Delete the whole cluster, with all data in it
	kind delete cluster --name $(CLUSTER)
