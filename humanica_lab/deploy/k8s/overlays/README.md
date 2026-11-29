# Overlays

An overlay is the base plus the changes for one environment. Only `local` exists in this lab.

For a real `eks` or `cce` overlay, you change these things:

| Item | Local | EKS or CCE |
| --- | --- | --- |
| Images | `kind load`, pull policy `IfNotPresent` | A registry (ECR or SWR), a fixed tag for each release |
| Postgres | StatefulSet in the cluster, 1 GiB | A bigger StatefulSet, or a managed database. Then remove the StatefulSet and point the Service at the managed host. |
| Storage class | kind `standard` | `gp3` on EKS, `csi-disk` on CCE |
| Secrets | `make secrets` from `.env` | External Secrets Operator, with AWS Secrets Manager or Huawei DEW |
| Resources | Small requests | Sized from a load test |
| Tenant pool | 2 slots | About 10 slots |
