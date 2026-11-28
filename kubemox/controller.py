"""In-cluster autoscaler loop.

Every poll it looks at:
  * pending pods the scheduler marked Unschedulable  -> scale up
  * kubemox-managed nodes with low requested usage  -> scale down (one at a time)

The decision functions work on plain dicts (the Kubernetes API JSON), so they
are easy to unit test. Scale operations run serially in this process, which is
why the Deployment must have exactly one replica.
"""
from __future__ import annotations

import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import MANAGED_LABEL
from .config import Config, ScalingConfig, VMSpec

log = logging.getLogger(__name__)

# Fraction of a new VM that is allocatable for pods (kubelet/system reserved, daemonsets).
NEW_NODE_ALLOCATABLE = 0.85
SAFE_TO_EVICT = ("cluster-autoscaler.kubernetes.io/safe-to-evict", "kubemox.io/safe-to-evict")
# nodeSelector keys every kubespray worker satisfies.
GENERIC_SELECTOR_KEYS = {"kubernetes.io/os", "kubernetes.io/arch", "beta.kubernetes.io/os",
                         "beta.kubernetes.io/arch", "node-role.kubernetes.io/worker"}

_SUFFIX = {"Ki": 2**10, "Mi": 2**20, "Gi": 2**30, "Ti": 2**40, "Pi": 2**50, "Ei": 2**60,
           "k": 10**3, "K": 10**3, "M": 10**6, "G": 10**9, "T": 10**12, "P": 10**15, "E": 10**18,
           "m": 10**-3, "": 1}
_QTY = re.compile(r"^([0-9.]+(?:[eE][-+]?[0-9]+)?)([A-Za-z]*)$")


def quantity(value) -> float:
    """Kubernetes quantity -> float in base units (cores, bytes)."""
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    m = _QTY.match(str(value).strip())
    if not m or m.group(2) not in _SUFFIX:
        raise ValueError(f"bad quantity {value!r}")
    return float(m.group(1)) * _SUFFIX[m.group(2)]


@dataclass
class Resources:
    cpu: float = 0.0     # cores
    memory: float = 0.0  # bytes

    def __add__(self, other: Resources) -> Resources:
        return Resources(self.cpu + other.cpu, self.memory + other.memory)

    def __sub__(self, other: Resources) -> Resources:
        return Resources(self.cpu - other.cpu, self.memory - other.memory)

    def fits_in(self, other: Resources) -> bool:
        return self.cpu <= other.cpu and self.memory <= other.memory


def pod_requests(pod: dict) -> Resources:
    spec = pod.get("spec", {})
    total = Resources()
    for c in spec.get("containers", []):
        req = (c.get("resources") or {}).get("requests") or {}
        total = total + Resources(quantity(req.get("cpu")), quantity(req.get("memory")))
    # init containers run before the others: the pod needs the max of them
    for c in spec.get("initContainers", []) or []:
        req = (c.get("resources") or {}).get("requests") or {}
        total = Resources(max(total.cpu, quantity(req.get("cpu"))),
                          max(total.memory, quantity(req.get("memory"))))
    return total


def new_node_capacity(vm: VMSpec) -> Resources:
    return Resources(vm.cores * NEW_NODE_ALLOCATABLE, vm.memory_mb * 2**20 * NEW_NODE_ALLOCATABLE)


def _owner_kinds(pod: dict) -> set[str]:
    return {o.get("kind") for o in pod.get("metadata", {}).get("ownerReferences") or []}


def _ts(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_unschedulable(pod: dict, now: datetime, grace: int) -> bool:
    if pod.get("status", {}).get("phase") != "Pending" or pod.get("spec", {}).get("nodeName"):
        return False
    if "DaemonSet" in _owner_kinds(pod):
        return False
    for cond in pod.get("status", {}).get("conditions") or []:
        if cond.get("type") == "PodScheduled" and cond.get("status") == "False" \
                and cond.get("reason") == "Unschedulable":
            since = _ts(cond.get("lastTransitionTime")) or _ts(pod["metadata"].get("creationTimestamp"))
            return since is None or (now - since).total_seconds() >= grace
    return False


def new_node_can_help(pod: dict, cfg: Config) -> bool:
    """Would a fresh kubemox worker satisfy this pod's nodeSelector and size?"""
    labels = {MANAGED_LABEL: "true", **cfg.kubespray.node_labels,
              "kubernetes.io/os": "linux"}
    for k, v in (pod.get("spec", {}).get("nodeSelector") or {}).items():
        if k in GENERIC_SELECTOR_KEYS and k not in labels:
            continue
        if labels.get(k) != v:
            return False
    return pod_requests(pod).fits_in(new_node_capacity(cfg.vm))


def nodes_needed(pending: list[dict], cfg: Config) -> int:
    """Bin-pack (first fit decreasing) pending pods onto new nodes."""
    cap = new_node_capacity(cfg.vm)
    reqs = sorted((pod_requests(p) for p in pending), key=lambda r: (r.cpu / cap.cpu + r.memory / cap.memory),
                  reverse=True)
    bins: list[Resources] = []
    for r in reqs:
        for i, used in enumerate(bins):
            if (used + r).fits_in(cap):
                bins[i] = used + r
                break
        else:
            bins.append(r)
    return len(bins)


def _node_ready(node: dict) -> bool:
    return any(c.get("type") == "Ready" and c.get("status") == "True"
               for c in node.get("status", {}).get("conditions") or [])


def _allocatable(node: dict) -> Resources:
    a = node.get("status", {}).get("allocatable") or {}
    return Resources(quantity(a.get("cpu")), quantity(a.get("memory")))


def _is_worker_pod(pod: dict) -> bool:
    if pod.get("status", {}).get("phase") in ("Succeeded", "Failed"):
        return False
    annotations = pod.get("metadata", {}).get("annotations") or {}
    if "kubernetes.io/config.mirror" in annotations:
        return False
    return "DaemonSet" not in _owner_kinds(pod)


@dataclass
class NodeUsage:
    name: str
    allocatable: Resources
    requested: Resources
    managed: bool
    schedulable: bool
    blockers: list[str] = field(default_factory=list)

    @property
    def utilization(self) -> float:
        a = self.allocatable
        cpu = self.requested.cpu / a.cpu if a.cpu else 1.0
        mem = self.requested.memory / a.memory if a.memory else 1.0
        return max(cpu, mem)

    @property
    def free(self) -> Resources:
        return self.allocatable - self.requested


def node_usage(nodes: list[dict], pods: list[dict]) -> dict[str, NodeUsage]:
    out: dict[str, NodeUsage] = {}
    for n in nodes:
        if not _node_ready(n):
            continue
        name = n["metadata"]["name"]
        labels = n["metadata"].get("labels") or {}
        taints = n.get("spec", {}).get("taints") or []
        no_schedule = any(t.get("effect") in ("NoSchedule", "NoExecute") for t in taints)
        out[name] = NodeUsage(
            name=name, allocatable=_allocatable(n), requested=Resources(),
            managed=labels.get(MANAGED_LABEL) == "true",
            schedulable=not n.get("spec", {}).get("unschedulable") and not no_schedule,
        )
    for p in pods:
        node = p.get("spec", {}).get("nodeName")
        if node not in out or not _is_worker_pod(p):
            continue
        u = out[node]
        u.requested = u.requested + pod_requests(p)
        meta = p.get("metadata", {})
        ann = meta.get("annotations") or {}
        if any(ann.get(k) == "false" for k in SAFE_TO_EVICT):
            u.blockers.append(f"{meta.get('namespace')}/{meta.get('name')} safe-to-evict=false")
        elif not meta.get("ownerReferences"):
            u.blockers.append(f"{meta.get('namespace')}/{meta.get('name')} has no controller")
    return out


def scale_down_candidate(usage: dict[str, NodeUsage], s: ScalingConfig) -> NodeUsage | None:
    """Lowest-utilized managed node whose pods fit on the remaining nodes."""
    managed = sorted((u for u in usage.values() if u.managed), key=lambda u: u.utilization)
    for cand in managed:
        if cand.utilization >= s.scale_down_utilization:
            continue
        if cand.blockers:
            log.info("%s is underused but kept: %s", cand.name, "; ".join(cand.blockers[:3]))
            continue
        spare = Resources()
        for other in usage.values():
            if other.name != cand.name and other.schedulable:
                spare = spare + Resources(max(other.free.cpu, 0), max(other.free.memory, 0))
        if cand.requested.fits_in(spare):
            return cand
        log.info("%s is underused but its pods don't fit on the other nodes", cand.name)
    return None


class Controller:
    def __init__(self, cfg: Config, runner, core_v1=None, api_client=None):
        self.cfg = cfg
        self.runner = runner
        if core_v1 is None:
            from kubernetes import client
            from kubernetes import config as kconfig

            try:
                kconfig.load_incluster_config()
            except kconfig.ConfigException:
                kconfig.load_kube_config()
            api_client = client.ApiClient()
            core_v1 = client.CoreV1Api(api_client)
        self.v1 = core_v1
        self.api_client = api_client
        self.last_up = 0.0
        self.last_down = 0.0
        self.unneeded_since: dict[str, float] = {}
        self.metrics = _Metrics.get()

    def _dicts(self, items) -> list[dict]:
        if self.api_client is None:
            return list(items)
        return [self.api_client.sanitize_for_serialization(i) for i in items]

    def snapshot(self) -> tuple[list[dict], list[dict]]:
        nodes = self._dicts(self.v1.list_node().items)
        pods = self._dicts(self.v1.list_pod_for_all_namespaces(
            field_selector="status.phase!=Succeeded,status.phase!=Failed").items)
        return nodes, pods

    def tick(self, now: float | None = None) -> str:
        clock = (lambda: now) if now is not None else time.time
        now = clock()
        s = self.cfg.scaling
        nodes, pods = self.snapshot()
        dt_now = datetime.fromtimestamp(now, tz=timezone.utc)
        ns = set(s.namespaces)
        pending = [p for p in pods if is_unschedulable(p, dt_now, s.pending_grace_seconds)
                   and (not ns or p["metadata"].get("namespace") in ns)]
        helpable = [p for p in pending if new_node_can_help(p, self.cfg)]
        if len(helpable) < len(pending):
            log.info("%d pending pod(s) can not be helped by a new worker (selector/size)",
                     len(pending) - len(helpable))
        usage = node_usage(nodes, pods)
        managed = sum(1 for u in usage.values() if u.managed)
        self.metrics.update(managed=managed, pending=len(helpable))

        # ---- scale up
        if helpable:
            self.unneeded_since.clear()
            if now - self.last_up < s.scale_up_cooldown_seconds:
                return "cooldown-up"
            want = min(nodes_needed(helpable, self.cfg), s.max_scale_up_step)
            log.info("%d unschedulable pod(s) -> scale up by %d", len(helpable), want)
            try:
                self.runner.scale_up(want)
                self.metrics.inc("up")
            except Exception:  # keep the loop alive
                log.exception("scale up failed")
                self.metrics.inc("failed")
            self.last_up = clock()
            return f"up:{want}"

        # ---- min_nodes
        if managed < s.min_nodes and now - self.last_up >= s.scale_up_cooldown_seconds:
            want = min(s.min_nodes - managed, s.max_scale_up_step)
            log.info("below min_nodes (%d < %d) -> scale up by %d", managed, s.min_nodes, want)
            try:
                self.runner.scale_up(want)
                self.metrics.inc("up")
            except Exception:
                log.exception("scale up failed")
                self.metrics.inc("failed")
            self.last_up = clock()
            return f"up:{want}"

        # ---- scale down
        if not s.scale_down_enabled or managed <= s.min_nodes:
            self.unneeded_since.clear()
            return "idle"
        if now - max(self.last_up, self.last_down) < s.scale_down_cooldown_seconds:
            return "cooldown-down"
        cand = scale_down_candidate(usage, s)
        if cand is None:
            self.unneeded_since.clear()
            return "idle"
        first = self.unneeded_since.setdefault(cand.name, now)
        for name in list(self.unneeded_since):
            if name != cand.name:
                del self.unneeded_since[name]
        if now - first < s.scale_down_unneeded_seconds:
            log.info("%s unneeded (%.0f%% requested) for %ds of %ds", cand.name,
                     cand.utilization * 100, now - first, s.scale_down_unneeded_seconds)
            return "unneeded"
        log.info("scale down %s (%.0f%% requested)", cand.name, cand.utilization * 100)
        try:
            self.runner.scale_down(cand.name)
            self.metrics.inc("down")
        except Exception:
            log.exception("scale down failed")
            self.metrics.inc("failed")
        self.unneeded_since.clear()
        self.last_down = clock()
        return f"down:{cand.name}"

    def run_forever(self, metrics_port: int = 8080) -> None:
        self.metrics.serve(metrics_port)
        log.info("kubemox controller started (min=%d max=%d dry_run=%s)",
                 self.cfg.scaling.min_nodes, self.cfg.scaling.max_nodes, self.cfg.scaling.dry_run)
        while True:
            try:
                self.tick()
            except Exception:
                log.exception("controller tick failed")
            time.sleep(self.cfg.scaling.poll_seconds)


class _Metrics:
    _instance: _Metrics | None = None

    @classmethod
    def get(cls) -> _Metrics:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        try:
            from prometheus_client import Counter, Gauge
        except ImportError:  # pragma: no cover
            self.enabled = False
            return
        self.enabled = True
        self.managed = Gauge("kubemox_managed_nodes", "Ready nodes created by kubemox")
        self.pending = Gauge("kubemox_unschedulable_pods", "Unschedulable pods a new node could fix")
        self.ops = Counter("kubemox_operations", "Scale operations", ["result"])

    def update(self, managed: int, pending: int) -> None:
        if self.enabled:
            self.managed.set(managed)
            self.pending.set(pending)

    def inc(self, result: str) -> None:
        if self.enabled:
            self.ops.labels(result=result).inc()

    def serve(self, port: int) -> None:
        if self.enabled:
            from prometheus_client import start_http_server

            start_http_server(port)
