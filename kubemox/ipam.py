"""Tiny IP allocator: first free address in the configured pool.

Proxmox is the source of truth: every kubemox VM keeps its address in
cloud-init ipconfig0, so 'used' = addresses of existing managed VMs plus
anything you list as reserved (e.g. by pinging or by NetBox, if you add it).
"""
from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from .config import NetworkConfig


def allocate(net: NetworkConfig, used: Iterable[str | None], reserved: Iterable[str] = ()) -> str:
    taken = {ipaddress.ip_address(a) for a in list(used) + list(reserved) if a}
    start = int(ipaddress.ip_address(net.pool_start))
    end = int(ipaddress.ip_address(net.pool_end))
    gw = ipaddress.ip_address(net.gateway)
    for i in range(start, end + 1):
        ip = ipaddress.ip_address(i)
        if ip not in taken and ip != gw:
            return str(ip)
    raise RuntimeError(f"IP pool {net.pool_start}-{net.pool_end} is exhausted")


def ipconfig0(net: NetworkConfig, ip: str) -> str:
    return f"ip={ip}/{net.prefixlen},gw={net.gateway}"
