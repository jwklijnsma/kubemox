#!/usr/bin/env python3
"""Ansible dynamic inventory: kubemox-managed Proxmox VMs as kubespray kube_node hosts.

Needs KUBEMOX_CONFIG, PVE_TOKEN_ID and PVE_TOKEN_SECRET in the environment.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from kubemox.inventory import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
