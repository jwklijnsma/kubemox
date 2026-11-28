# In the cluster

One `Deployment` runs `kubemox controller`. It needs **read** access to nodes and pods
only; the node changes are done by kubespray over SSH.

```bash
kubectl create ns kubemox
kubectl -n kubemox create secret generic kubemox-proxmox \
  --from-literal=PVE_TOKEN_ID='kubemox@pve!autoscaler' --from-literal=PVE_TOKEN_SECRET='...'
kubectl -n kubemox create secret generic kubemox-ssh \
  --from-file=id_ed25519=$HOME/.ssh/k8s_ed25519 --from-file=id_ed25519.pub=$HOME/.ssh/k8s_ed25519.pub
```

Edit before applying:

- `deploy/config.yaml` — your settings (it becomes the `kubemox-config` ConfigMap),
- `deploy/deployment.yaml` — `INVENTORY_REPO` / `INVENTORY_PATH`, or the inventory ConfigMap,
- `deploy/kustomization.yaml` — the image tag (a release like `0.1.0`, or `main`).

```bash
kubectl apply -k deploy/
kubectl -n kubemox logs -f deploy/kubemox
```

!!! tip "Start with a dry run"
    `KUBEMOX_DRY_RUN=true` in the Deployment logs every decision and command and
    changes nothing. Switch it to `false` once the plan looks right.

## What the Deployment does

- **One replica, `Recreate`**: operations run one after another in the pod.
- **Never on its own nodes**: node affinity `kubemox.io/managed DoesNotExist`, and it
  tolerates the control-plane taint, so it can live on a control-plane node.
- **Non-root, read-only root filesystem**; ansible writes to `/work` and `/tmp`.
- **Metrics** on port `8080` (`prometheus.io/scrape` annotations are set).

## Image

`ghcr.io/jwklijnsma/kubemox` contains Python, kubespray (`KUBESPRAY_VERSION`), the
`community.proxmox` collection and kubemox. Build your own for another kubespray release:

```bash
docker build --build-arg KUBESPRAY_VERSION=v2.29.1 -t ghcr.io/<you>/kubemox:ks-2.29.1 .
```
