# Kubernetes Learning

Hands-on notes for Kubernetes on a local `kind` cluster.
The example follows a real project shape: a data pipeline that loads Postgres, and an app server that reads it.

## Tools

| Tool | Job |
| --- | --- |
| `kind` | Creates a local cluster. Each node is a Docker container. |
| `kubectl` | Talks to the cluster. You create, read, and delete objects with it. |
| `helm` | Installs a bundle of YAML files (a chart) with one command. Not needed yet. |

## Concepts

```text
Cluster
├── Control plane   API server, scheduler, controllers: decide what runs, and where
└── Worker nodes    machines that run the pods
        └── Pod     one or more containers (the smallest unit)
```

You declare the state you want, for example "run 2 copies". Kubernetes keeps that state true.

## The example

```text
                 ┌─────────────┐   daily 02:00   ┌─────────────┐
                 │  CronJob    │ ──────────────► │  Job / Pod  │
                 │ (step 6)    │                 │ (step 5)    │
                 └─────────────┘                 └──────┬──────┘
                                                        │ writes
 ┌─────────────┐   call    ┌─────────────┐   reads      ▼
 │  Client     │ ────────► │ app-server  │ ──────► ┌─────────────┐
 └─────────────┘           │ Deployment  │         │  postgres   │
                           │ + Service   │         │ Deployment  │
                           │ (steps 2-3) │         │ + Service   │
                           └─────────────┘         │ (step 4)    │
                                                   └─────────────┘
```

| Example object | Role in the real project |
| --- | --- |
| `app-server` Deployment | The app server that serves the dashboard and the AI advisor |
| `postgres` Deployment | The read-only data layer |
| `pipeline-run` Job | One ETL run (extract, transform, load) |
| `pipeline-daily` CronJob | The daily schedule for operational data |

## Steps

| File | Object | What you learn |
| --- | --- | --- |
| `01-pod.yaml` | Pod | The smallest unit. A deleted pod does not come back. The file also lists the common fields that you can change: resources, env, probes, volumes, and more. |
| `02-deployment.yaml` | Deployment | Keeps N pods alive. It replaces a pod that dies. |
| `03-service.yaml` | Service | One stable name for changing pods. |
| `04-postgres.yaml` | ConfigMap, Secret, Deployment, Service | Configuration outside the image. |
| `05-job.yaml` | Job | A pod that runs to the end, then stops. It retries on failure. |
| `06-cronjob.yaml` | CronJob | A job on a schedule. |

## Run it

Create the cluster:

```bash
kind create cluster --name lab
kubectl get nodes
```

Step 1. Apply a pod, call it, then delete it:

```bash
kubectl apply -f 01-pod.yaml
kubectl port-forward pod/hello-pod 8080:8080   # open a second terminal for curl
curl localhost:8080
kubectl delete pod hello-pod                   # it does not come back
```

Step 2. Apply the deployment, then delete one pod:

```bash
kubectl apply -f 02-deployment.yaml
kubectl get pods -o wide
kubectl delete pod <one-pod-name>              # the deployment starts a new pod
kubectl get pods -w
```

Step 3. Apply the service and call it:

```bash
kubectl apply -f 03-service.yaml
kubectl port-forward svc/app-server 8080:80
curl localhost:8080
```

Step 4. Apply Postgres and wait until it is ready:

```bash
kubectl apply -f 04-postgres.yaml
kubectl rollout status deployment/postgres
```

Step 5. Run the pipeline job, then read the row it wrote:

```bash
kubectl apply -f 05-job.yaml
kubectl logs job/pipeline-run
kubectl exec deploy/postgres -- psql -U pipeline -d analytics -c "SELECT * FROM daily_load;"
```

Step 6. Apply the cronjob and start one run by hand:

```bash
kubectl apply -f 06-cronjob.yaml
kubectl create job --from=cronjob/pipeline-daily manual-run
kubectl get jobs
```

Clean up:

```bash
kind delete cluster --name lab
```

## Useful commands

| Command | Use |
| --- | --- |
| `kubectl get pods,svc,deploy,jobs` | List the main objects |
| `kubectl describe pod <name>` | See events. Start here when a pod does not start. |
| `kubectl logs <pod>` | Read the container output |
| `kubectl exec -it <pod> -- sh` | Open a shell in a pod |
| `kubectl delete -f <file>` | Remove what a file created |

## Next topics

- Build your own image and load it with `kind load docker-image <name> --name lab`.
- Add a persistent volume, so Postgres keeps data after a restart.
- Run the pipeline from Airflow with `KubernetesPodOperator`.
- Install a chart with `helm`, for example Airflow.

## Go deeper later

Topic: Airflow instead of CronJob (step 6).

- The pipeline team uses Airflow to schedule the ETL. Airflow adds retries, task order, and a UI.
- Airflow still runs each task as a pod on Kubernetes. The Airflow operator for this is `KubernetesPodOperator`.
- Goal: write a small DAG that starts the step 5 job pod on `kind`.
- Reference: <https://airflow.apache.org/docs/apache-airflow/2.4.3/kubernetes.html>
- Questions to answer:
  - How does a DAG task become a pod?
  - Where do the pod image, env, and resources come from?
  - How does Airflow itself run on Kubernetes?
