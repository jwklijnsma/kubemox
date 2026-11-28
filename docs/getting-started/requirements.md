# Requirements

| What | Notes |
|---|---|
| Proxmox VE 8 or 9 | One node or a cluster; the API reachable from where kubemox runs |
| A kubespray cluster | Deployed with kubespray, and you still have its inventory (`hosts.yaml` + `group_vars/`) |
| The same kubespray version | The image/runner must use the kubespray release that built the cluster (`KUBESPRAY_VERSION`) |
| A cloud-init template | Ubuntu 24.04 works out of the box — see [Proxmox preparation](proxmox.md) |
| A free IP range | Static addresses for new workers, outside your DHCP pool |
| SSH key | The key kubespray uses for your nodes; its public half goes into new VMs |
| Python 3.10+ | Only for the CLI mode; the container image has everything |

## Network

The machine running kubemox (the controller pod, your jumphost or the runner) must reach:

- the Proxmox API (`https://<host>:8006`, or behind your reverse proxy),
- every cluster node over SSH (kubespray gathers facts from all nodes),
- the IP pool of new workers over SSH.

New workers must reach the control plane / API VIP like your existing workers do.
