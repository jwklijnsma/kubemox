from datetime import datetime, timedelta, timezone

import pytest

from kubemox import MANAGED_LABEL
from kubemox.controller import (
    Controller,
    is_unschedulable,
    new_node_can_help,
    node_usage,
    nodes_needed,
    quantity,
    scale_down_candidate,
)

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def ts(seconds_ago):
    return (NOW - timedelta(seconds=seconds_ago)).isoformat().replace("+00:00", "Z")


def pod(name, cpu="500m", mem="512Mi", node=None, pending_for=None, owner="ReplicaSet",
        selector=None, annotations=None):
    p = {
        "metadata": {"name": name, "namespace": "default", "creationTimestamp": ts(3600),
                     "annotations": annotations or {},
                     "ownerReferences": [{"kind": owner}] if owner else []},
        "spec": {"containers": [{"resources": {"requests": {"cpu": cpu, "memory": mem}}}],
                 "nodeSelector": selector or {}},
        "status": {"phase": "Running"},
    }
    if node:
        p["spec"]["nodeName"] = node
    if pending_for is not None:
        p["status"] = {"phase": "Pending", "conditions": [{
            "type": "PodScheduled", "status": "False", "reason": "Unschedulable",
            "lastTransitionTime": ts(pending_for)}]}
    return p


def node(name, cpu="4", mem="8Gi", managed=False, unschedulable=False):
    return {
        "metadata": {"name": name, "labels": {MANAGED_LABEL: "true"} if managed else {}},
        "spec": {"unschedulable": unschedulable},
        "status": {"allocatable": {"cpu": cpu, "memory": mem},
                   "conditions": [{"type": "Ready", "status": "True"}]},
    }


def test_quantity():
    assert quantity("250m") == pytest.approx(0.25)
    assert quantity("2") == 2
    assert quantity("1Gi") == 2**30
    assert quantity("1G") == 10**9
    assert quantity(None) == 0


def test_unschedulable_grace_and_daemonsets():
    assert is_unschedulable(pod("a", pending_for=120), NOW, 60)
    assert not is_unschedulable(pod("b", pending_for=10), NOW, 60)
    assert not is_unschedulable(pod("c", pending_for=120, owner="DaemonSet"), NOW, 60)
    assert not is_unschedulable(pod("d"), NOW, 60)


def test_new_node_can_help(cfg):
    assert new_node_can_help(pod("a"), cfg)
    assert new_node_can_help(pod("a", selector={"kubernetes.io/os": "linux"}), cfg)
    assert not new_node_can_help(pod("gpu", selector={"gpu": "true"}), cfg)
    assert not new_node_can_help(pod("huge", cpu="16"), cfg)


def test_nodes_needed_bin_packs(cfg):
    # new node: 4 cores * 0.85 = 3.4 cores
    assert nodes_needed([pod(str(i), cpu="1") for i in range(3)], cfg) == 1
    assert nodes_needed([pod(str(i), cpu="1") for i in range(4)], cfg) == 2
    assert nodes_needed([pod("m", cpu="100m", mem="6Gi"), pod("n", cpu="100m", mem="6Gi")], cfg) == 2


def test_scale_down_candidate(cfg):
    nodes = [node("w1"), node("auto1", managed=True), node("auto2", managed=True)]
    pods = [pod("x", cpu="3", node="w1"), pod("y", cpu="200m", node="auto1"),
            pod("z", cpu="2", node="auto2"), pod("ds", cpu="1", node="auto1", owner="DaemonSet")]
    usage = node_usage(nodes, pods)
    assert usage["auto1"].requested.cpu == pytest.approx(0.2)  # daemonset ignored
    assert scale_down_candidate(usage, cfg.scaling).name == "auto1"


def test_scale_down_blocked(cfg):
    nodes = [node("auto1", managed=True), node("w1")]
    pods = [pod("bare", node="auto1", owner=None)]
    assert scale_down_candidate(node_usage(nodes, pods), cfg.scaling) is None
    pods = [pod("keep", node="auto1",
                annotations={"cluster-autoscaler.kubernetes.io/safe-to-evict": "false"})]
    assert scale_down_candidate(node_usage(nodes, pods), cfg.scaling) is None
    # no room elsewhere
    nodes = [node("auto1", managed=True), node("w1", cpu="1")]
    pods = [pod("p", cpu="1", node="auto1"), pod("q", cpu="900m", node="w1")]
    assert scale_down_candidate(node_usage(nodes, pods), cfg.scaling) is None


class FakeV1:
    def __init__(self, nodes, pods):
        self.nodes, self.pods = nodes, pods

    def list_node(self):
        return type("L", (), {"items": self.nodes})()

    def list_pod_for_all_namespaces(self, field_selector=None):
        return type("L", (), {"items": self.pods})()


class FakeRunner:
    def __init__(self):
        self.calls = []

    def scale_up(self, n):
        self.calls.append(("up", n))

    def scale_down(self, name):
        self.calls.append(("down", name))


def test_controller_scale_up_then_down(cfg):
    runner = FakeRunner()
    v1 = FakeV1([node("w1", cpu="2")], [pod(f"p{i}", cpu="1", pending_for=300) for i in range(5)])
    c = Controller(cfg, runner, core_v1=v1)
    assert c.tick(NOW.timestamp()) == "up:2"  # 5 cores -> 2 nodes, capped by max_scale_up_step
    assert runner.calls == [("up", 2)]

    # pods scheduled, one managed node almost idle
    v1.nodes = [node("w1", cpu="8"), node("auto1", managed=True)]
    v1.pods = [pod("a", cpu="100m", node="auto1")]
    t = NOW.timestamp() + 1000
    assert c.tick(t) == "unneeded"
    assert c.tick(t + 30) == "unneeded"
    assert c.tick(t + 61) == "down:auto1"
    assert runner.calls[-1] == ("down", "auto1")


def test_controller_respects_min_nodes(cfg):
    cfg.scaling.min_nodes = 1
    runner = FakeRunner()
    c = Controller(cfg, runner, core_v1=FakeV1([node("w1")], []))
    assert c.tick(NOW.timestamp()) == "up:1"
    c2 = Controller(cfg, FakeRunner(), core_v1=FakeV1([node("w1"), node("a", managed=True)], []))
    assert c2.tick(NOW.timestamp()) == "idle"
