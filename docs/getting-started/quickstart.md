# Quick start

From your jumphost, with your kubespray inventory at hand.

```bash
git clone https://github.com/jwklijnsma/kubemox && cd kubemox
git clone --depth 1 --branch v2.29.1 https://github.com/kubernetes-sigs/kubespray /opt/kubespray
python3 -m venv .venv && . .venv/bin/activate
pip install -r /opt/kubespray/requirements.txt
pip install -e .
ansible-galaxy collection install -r ansible/requirements.yml
```

Use the kubespray tag your cluster was built with.

1. Copy `deploy/config.yaml` to `config.yaml` and set the Proxmox host, allowed nodes,
   template, VM size, IP pool and `kubespray.inventory` (see [config.yaml](../configuration/config.md)).
2. Export the token:

    ```bash
    export KUBEMOX_CONFIG=$PWD/config.yaml
    export PVE_TOKEN_ID='kubemox@pve!autoscaler' PVE_TOKEN_SECRET='...'
    ```

3. Look before you leap:

    ```bash
    kubemox --dry-run up 1     # prints the VM it would create and every ansible command
    ```

4. Add a worker, check it, remove it again:

    ```bash
    kubemox up 1
    kubemox list
    kubectl get nodes -l kubemox.io/managed=true
    kubemox down k8s-auto-7000
    ```

When that works, run it [in the cluster](../run/in-cluster.md) for automatic scaling.
