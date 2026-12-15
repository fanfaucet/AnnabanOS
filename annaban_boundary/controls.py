"""Deterministic bounded traversal and explicit policy gates.

This module is an advisory control primitive. It does not create a network data
diode or provide production-grade authorization by itself; deployments must
enforce the one-way transport boundary outside this process as well.
"""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Iterable, Mapping


@dataclass(frozen=True)
class TraversalLimits:
    max_depth: int = 4
    max_nodes: int = 100
    max_edges: int = 250

    def __post_init__(self) -> None:
        if self.max_depth < 0:
            raise ValueError("max_depth must be >= 0")
        if self.max_nodes < 1:
            raise ValueError("max_nodes must be >= 1")
        if self.max_edges < 0:
            raise ValueError("max_edges must be >= 0")


@dataclass(frozen=True)
class PolicyGate:
    """Explicit allow-list policy; missing permissions are denied."""
    policy_version: str
    allowed_operations: frozenset[str]
    allowed_nodes: frozenset[str]

    def __post_init__(self) -> None:
        if not self.policy_version.strip():
            raise ValueError("policy_version is required")

    def permits_operation(self, operation: str) -> bool:
        return operation in self.allowed_operations

    def permits_node(self, node: str) -> bool:
        return node in self.allowed_nodes


@dataclass(frozen=True)
class TraversalResult:
    status: str
    visited: tuple[str, ...]
    blocked_nodes: tuple[str, ...]
    examined_edges: int
    truncated: bool
    policy_version: str
    reason: str


def bounded_traverse(
    graph: Mapping[str, Iterable[str]],
    start: str,
    limits: TraversalLimits,
    policy: PolicyGate,
    *,
    operation: str = "read",
) -> TraversalResult:
    """Traverse a graph breadth-first within explicit policy and resource bounds.

    The graph is treated as untrusted, read-only input. No graph mutation,
    network access, or external action is performed. Unknown nodes are denied.
    """
    if not policy.permits_operation(operation):
        return TraversalResult(
            "blocked", (), (start,), 0, False, policy.policy_version,
            "operation_not_permitted",
        )
    if not policy.permits_node(start):
        return TraversalResult(
            "blocked", (), (start,), 0, False, policy.policy_version,
            "start_node_not_permitted",
        )

    queue = deque([(start, 0)])
    visited: list[str] = []
    seen = {start}
    blocked: list[str] = []
    examined_edges = 0
    truncated = False

    while queue:
        node, depth = queue.popleft()
        if len(visited) >= limits.max_nodes:
            truncated = True
            break
        visited.append(node)

        neighbors = graph.get(node, ())
        if depth >= limits.max_depth:
            # A non-empty adjacency list indicates work was cut off by depth.
            try:
                if next(iter(neighbors), None) is not None:
                    truncated = True
            except TypeError:
                truncated = True
            continue

        for neighbor in neighbors:
            if examined_edges >= limits.max_edges:
                truncated = True
                break
            examined_edges += 1

            if neighbor in seen:
                continue
            if not policy.permits_node(neighbor):
                blocked.append(neighbor)
                continue
            if len(visited) + len(queue) >= limits.max_nodes:
                truncated = True
                break
            seen.add(neighbor)
            queue.append((neighbor, depth + 1))
        if truncated and examined_edges >= limits.max_edges:
            break

    return TraversalResult(
        status="review_required" if truncated or blocked else "bounded",
        visited=tuple(visited),
        blocked_nodes=tuple(dict.fromkeys(blocked)),
        examined_edges=examined_edges,
        truncated=truncated,
        policy_version=policy.policy_version,
        reason="bounds_reached_or_policy_denial" if truncated or blocked else "completed_within_policy",
    )


@dataclass(frozen=True)
class AcceptedState:
    """Read-only snapshot; transitions produce a new snapshot, never mutate this one."""
    revision: int
    values: Mapping[str, Any]

    @classmethod
    def create(cls, revision: int, values: Mapping[str, Any]) -> "AcceptedState":
        if revision < 0:
            raise ValueError("revision must be >= 0")
        # Shallow immutable copy: callers should use immutable values or serialize
        # nested values before acceptance.
        return cls(revision=revision, values=MappingProxyType(dict(values)))

    def propose_transition(
        self,
        changes: Mapping[str, Any],
        *,
        expected_revision: int,
        human_authorized: bool,
    ) -> "AcceptedState":
        """Return a new state only with matching revision and explicit human approval."""
        if expected_revision != self.revision:
            raise ValueError("revision_conflict")
        if not human_authorized:
            raise PermissionError("human_authorization_required")
        updated = dict(self.values)
        updated.update(changes)
        return AcceptedState.create(self.revision + 1, updated)


@dataclass(frozen=True)
class InboundRecord:
    """Data-only envelope; deliberately exposes no command or callback field."""
    source_id: str
    payload: Mapping[str, Any]
    provenance: str

    @classmethod
    def receive(
        cls, source_id: str, payload: Mapping[str, Any], provenance: str
    ) -> "InboundRecord":
        if not source_id.strip() or not provenance.strip():
            raise ValueError("source_id and provenance are required")
        return cls(source_id, MappingProxyType(dict(payload)), provenance)
