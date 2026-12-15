"""Propagation algebra over the causal graph of evidence, facts, checks, projections and packs.

Responsible for: the acyclic dependency graph; strength computed per proof path as the
weakest-link meet along that path; contested flags as a union over the causal cone;
staleness flowing to every dependent.
Must not: compute a global minimum over unrelated nodes, collapse CONTESTED, allow a
cycle (it is a hard error), clear staleness (re-issue belongs to the lifecycle), raise
for a path explosion (it is returned as a refusal), or import any other layer.

Known imprecision: the meet of two different source classes is COMPOSITE, a valid lower
bound but not the greatest one. Consequence: some conclusions read weaker than they are.
This is deliberate and sound; replacing it with a "closer" join would risk overstating
strength. Do not fix it by raising the bound.
"""
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from app.domain.epistemic import STANCE_STATE, EpistemicState, Standing, join
from app.domain.evidence import Stance
from app.domain.evidence_profile import EvidenceProfile, Question, maximal, meet

MAX_PROOF_PATHS = 10_000


class NodeKind(StrEnum):
    """What a node in the causal graph is."""

    EVIDENCE = "evidence"
    FACT = "fact"
    CHECK = "check"
    PROJECTION = "projection"
    PACK = "pack"


class CycleError(Exception):
    """Raised when a dependency would make the causal graph cyclic. Never downgraded."""


class UnknownNodeError(KeyError):
    """Raised when an operation names a node that was never added."""


PATH_LIMIT_REFUSAL_CODE = "path_limit_exceeded"


@dataclass(frozen=True)
class PathRefusal:
    """Returned, never raised, when a node has more proof paths than MAX_PROOF_PATHS.
    The code is stable; the refusal catalogue maps it to claimant-facing wording."""

    code: str
    reason: str


class _PathLimitExceeded(Exception):
    """Internal signal inside proof_paths; converted to PathRefusal before it leaves this module."""


@dataclass(frozen=True)
class PathStrength:
    """Strength of one proof path, root first. profile is None if no node on the path has one."""

    path: tuple[str, ...]
    profile: EvidenceProfile | None


class EvidenceGraph:
    """Mutable causal graph. An edge dependent -> premise means dependent relies on premise."""

    def __init__(self) -> None:
        self._kind: dict[str, NodeKind] = {}
        self._profile: dict[str, EvidenceProfile | None] = {}
        self._own: dict[str, EpistemicState] = {}
        self._premises: dict[str, set[str]] = {}
        self._dependents: dict[str, set[str]] = {}
        self._stale: set[str] = set()

    def add_node(self, node_id: str, kind: NodeKind, profile: EvidenceProfile | None = None) -> None:
        """Add a node; adding an existing id is an error so nothing is silently replaced."""
        if node_id in self._kind:
            raise ValueError(f"node already exists: {node_id}")
        self._kind[node_id] = kind
        self._profile[node_id] = profile
        self._own[node_id] = EpistemicState.UNKNOWN
        self._premises[node_id] = set()
        self._dependents[node_id] = set()

    def _require(self, node_id: str) -> None:
        if node_id not in self._kind:
            raise UnknownNodeError(node_id)

    def add_dependency(self, dependent: str, premise: str) -> None:
        """Record that dependent relies on premise. Raises CycleError if that closes a cycle.
        A stale premise makes the new dependent stale at once."""
        self._require(dependent)
        self._require(premise)
        if dependent == premise or dependent in self.cone(premise):
            raise CycleError(f"dependency {dependent} -> {premise} would create a cycle")
        self._premises[dependent].add(premise)
        self._dependents[premise].add(dependent)
        if premise in self._stale:
            self.mark_stale(dependent)

    def record(self, node_id: str, stance: Stance) -> EpistemicState:
        """Add one piece of evidence for or against a node. Only ever joins; returns the new own state."""
        self._require(node_id)
        self._own[node_id] = join(self._own[node_id], STANCE_STATE[stance])
        return self._own[node_id]

    def own_state(self, node_id: str) -> EpistemicState:
        """State from the node's own evidence links alone."""
        self._require(node_id)
        return self._own[node_id]

    def cone(self, node_id: str) -> frozenset[str]:
        """The node and everything it transitively depends on."""
        self._require(node_id)
        seen: set[str] = set()
        stack = [node_id]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(self._premises[current])
        return frozenset(seen)

    def is_contested(self, node_id: str) -> bool:
        """True if anything in the causal cone is contested."""
        return any(self._own[n] == EpistemicState.CONTESTED for n in self.cone(node_id))

    def effective_state(self, node_id: str) -> Standing:
        """What a reader may be told. CONTESTED if anything in the cone is contested; else the
        node's own CONTRADICTED; else RESTS_ON_CONTRADICTED if any premise in the cone is
        CONTRADICTED (never SUPPORTED, and not CONTRADICTED since the node itself has no
        evidence against it); else the node's own state."""
        if self.is_contested(node_id):
            return Standing.CONTESTED
        own = self._own[node_id]
        if own == EpistemicState.CONTRADICTED:
            return Standing.CONTRADICTED
        if any(self._own[n] == EpistemicState.CONTRADICTED for n in self.cone(node_id) if n != node_id):
            return Standing.RESTS_ON_CONTRADICTED
        return Standing(own.value)

    def mark_stale(self, node_id: str) -> frozenset[str]:
        """Mark a node and every dependent, transitively, stale. Returns the newly stale set."""
        self._require(node_id)
        newly: set[str] = set()
        stack = [node_id]
        while stack:
            current = stack.pop()
            if current in self._stale:
                continue
            self._stale.add(current)
            newly.add(current)
            stack.extend(self._dependents[current])
        return frozenset(newly)

    def is_stale(self, node_id: str) -> bool:
        """True once the node or anything it depends on has been marked stale."""
        self._require(node_id)
        return node_id in self._stale

    def stale_nodes(self) -> frozenset[str]:
        """All stale node ids."""
        return frozenset(self._stale)

    def proof_paths(self, node_id: str) -> Iterator[tuple[str, ...]]:
        """Every path from a premise-free node up to node_id, root first."""
        self._require(node_id)
        count = 0
        stack: list[tuple[str, tuple[str, ...]]] = [(node_id, (node_id,))]
        while stack:
            current, suffix = stack.pop()
            premises = self._premises[current]
            if not premises:
                count += 1
                if count > MAX_PROOF_PATHS:
                    raise _PathLimitExceeded
                yield suffix
                continue
            for p in sorted(premises):
                stack.append((p, (p, *suffix)))

    def path_strengths(self, node_id: str) -> list[PathStrength] | PathRefusal:
        """Weakest-link meet along each proof path of node_id separately. Nodes outside
        the cone never influence the result. Over MAX_PROOF_PATHS returns a PathRefusal."""
        out: list[PathStrength] = []
        try:
            paths = list(self.proof_paths(node_id))
        except _PathLimitExceeded:
            return PathRefusal(PATH_LIMIT_REFUSAL_CODE, f"more than {MAX_PROOF_PATHS} proof paths")
        for path in paths:
            profile: EvidenceProfile | None = None
            for n in path:
                p = self._profile[n]
                if p is not None:
                    profile = p if profile is None else meet(profile, p)
            out.append(PathStrength(path, profile))
        return out

    def strongest(self, node_id: str, question: Question) -> list[EvidenceProfile] | PathRefusal:
        """Maximal path strengths; several are returned when paths are incomparable."""
        strengths = self.path_strengths(node_id)
        if isinstance(strengths, PathRefusal):
            return strengths
        return maximal([s.profile for s in strengths if s.profile is not None], question)

    def topological_order(self) -> list[str]:
        """Premises before dependents. Raises CycleError if the graph is somehow cyclic."""
        indegree = {n: len(p) for n, p in self._premises.items()}
        ready = sorted(n for n, d in indegree.items() if d == 0)
        order: list[str] = []
        while ready:
            n = ready.pop()
            order.append(n)
            for d in sorted(self._dependents[n]):
                indegree[d] -= 1
                if indegree[d] == 0:
                    ready.append(d)
        if len(order) != len(self._kind):
            raise CycleError("causal graph contains a cycle")
        return order
