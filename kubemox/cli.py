"""kubemox command line.

  kubemox up [N]          add N workers (default 1)
  kubemox down NODE       drain + remove NODE with kubespray, then delete its VM
  kubemox list            show kubemox-managed VMs
  kubemox inventory       print the dynamic inventory JSON
  kubemox controller      run the in-cluster autoscaler loop
"""
from __future__ import annotations

import argparse
import json
import logging
import sys

from . import __version__
from . import config as config_mod


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="kubemox", description="Scale kubespray workers on Proxmox VE")
    ap.add_argument("-c", "--config", 
                    help="config file (default $KUBEMOX_CONFIG or /etc/kubemox/config.yaml)")
    ap.add_argument("--dry-run", action="store_true", help="plan only, run nothing")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("up", help="add worker node(s)")
    up.add_argument("count", nargs="?", type=int, default=1)
    down = sub.add_parser("down", help="remove a worker node")
    down.add_argument("node")
    down.add_argument("--force", action="store_true", help="ignore min_nodes")
    sub.add_parser("list", help="list managed VMs")
    sub.add_parser("inventory", help="print dynamic inventory")
    ctl = sub.add_parser("controller", help="run the autoscaler loop")
    ctl.add_argument("--metrics-port", type=int, default=8080)
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    cfg = config_mod.load(args.config)
    if args.dry_run:
        cfg.scaling.dry_run = True

    from .pve import Proxmox
    from .runner import Runner, ScaleError

    pve = Proxmox(cfg)
    if args.cmd == "list":
        for vm in pve.managed_vms():
            print(f"{vm.vmid:<6} {vm.name:<24} {vm.node:<12} {vm.status:<9} {vm.ip or '-'}")
        return 0
    if args.cmd == "inventory":
        from .inventory import build

        print(json.dumps(build(cfg, pve.managed_vms()), indent=2))
        return 0

    runner = Runner(cfg, pve)
    try:
        if args.cmd == "up":
            for n in runner.scale_up(args.count):
                print(f"added {n.name} ({n.ip}) on {n.pve_node}")
        elif args.cmd == "down":
            runner.scale_down(args.node, force=args.force)
            print(f"removed {args.node}")
        elif args.cmd == "controller":
            from .controller import Controller

            Controller(cfg, runner).run_forever(args.metrics_port)
    except ScaleError as exc:
        logging.getLogger("kubemox").error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
