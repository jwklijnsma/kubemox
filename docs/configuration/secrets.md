# Secrets

Secrets never go in `config.yaml`.

| Secret | Used for | Where |
|---|---|---|
| `PVE_TOKEN_ID` | Proxmox API token id, `user@realm!name` | environment |
| `PVE_TOKEN_SECRET` | Proxmox API token secret | environment |
| SSH private key | kubespray SSH to all nodes | file at `kubespray.ssh_private_key` |

=== "In the cluster"

    ```bash
    kubectl -n kubemox create secret generic kubemox-proxmox \
      --from-literal=PVE_TOKEN_ID='kubemox@pve!autoscaler' --from-literal=PVE_TOKEN_SECRET='...'
    kubectl -n kubemox create secret generic kubemox-ssh \
      --from-file=id_ed25519=$HOME/.ssh/k8s_ed25519 --from-file=id_ed25519.pub=$HOME/.ssh/k8s_ed25519.pub
    ```

    The init container copies the key with mode `0600`, because ssh refuses
    group-readable keys.

=== "CLI"

    ```bash
    export PVE_TOKEN_ID='kubemox@pve!autoscaler' PVE_TOKEN_SECRET='...'
    ```

=== "GitHub Actions"

    Environment `kubemox`: `PVE_TOKEN_ID`, `PVE_TOKEN_SECRET`, `SSH_PRIVATE_KEY`
    and optionally `KUBEMOX_CONFIG` (the whole file). See [GitHub Actions](../run/github-actions.md).
