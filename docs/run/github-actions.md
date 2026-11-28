# GitHub Actions

`.github/workflows/scale.yml` runs `kubemox up`, `down` or `list` by hand from the
**Actions** tab, on a self-hosted runner with the label `proxmox` — the same kind of
runner shift-mox uses (an LXC on the Proxmox host works well).

## One-time setup

1. A self-hosted runner with labels `self-hosted, linux, proxmox`, `python3`, `git` and
   SSH access to the cluster nodes.
2. **Settings › Environments › New environment** `kubemox`, with secrets:

    | Secret | Value |
    |---|---|
    | `PVE_TOKEN_ID` | `kubemox@pve!autoscaler` |
    | `PVE_TOKEN_SECRET` | token UUID |
    | `SSH_PRIVATE_KEY` | the kubespray SSH key |
    | `KUBEMOX_CONFIG` | optional: the whole `config.yaml` |

    Add required reviewers to the environment for an approval click before each run.

3. **Variables** (repo or environment):

    | Variable | Default | |
    |---|---|---|
    | `KUBESPRAY_VERSION` | `v2.29.1` | must match the cluster; also used for image builds |
    | `KUBESPRAY_INVENTORY` | from config | inventory dir on the runner, e.g. `/root/infra/inventory/k8s` |
    | `KUBEMOX_CONFIG_PATH` | `deploy/config.yaml` | config on the runner, when `KUBEMOX_CONFIG` isn't set |

## Run

**Actions › Scale workers on Proxmox › Run workflow**: pick `up` with a count, or
`down` with a node name. **Dry run is on by default** — untick it to really scale.
kubespray and a venv are cached per version in `~/.cache/kubemox` on the runner.

## The other workflows

| Workflow | What it does |
|---|---|
| `lint.yml` | ruff, pytest, playbook syntax check, ansible-lint, kustomize, shellcheck |
| `docs.yml` | builds this site with Zensical and publishes it to GitHub Pages |
| `image.yml` | builds the image on PRs, pushes `:main` and `:sha-…` from main |
| `release.yml` / `auto-release.yml` | tags `vX.Y.Z`, GitHub release notes, image `:X.Y.Z`, `:X.Y`, `:latest` |
| `renovate.yml` / `automerge.yml` | dependency PRs, merged automatically for patch/minor when checks pass |
| `reviewdog.yml` | actionlint, shellcheck, ruff, yamllint, ansible-lint as PR comments |
