"""kubemox - scale Kubernetes worker nodes on Proxmox VE with kubespray."""

__version__ = "0.1.0"

# Label kubespray puts on every node this tool creates (via node_labels).
MANAGED_LABEL = "kubemox.io/managed"
# Proxmox tag on every VM this tool creates. Proxmox tags allow [a-z0-9_-.+].
DEFAULT_TAG = "kubemox"
