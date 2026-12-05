"""Neutral API for the simulated authority service, workload and protected sink."""
from dataclasses import dataclass
from typing import FrozenSet, Optional, Protocol, Tuple

Atom = Tuple[str, int]
Support = FrozenSet[Atom]


@dataclass(frozen=True)
class Envelope:
    operation: str
    target: str
    payload: str
    recipient: str = "internal-release-ledger"
    purpose: str = "release-validation"
    generation: int = 0


@dataclass(frozen=True)
class Justification:
    witness_id: str
    envelope: Envelope
    atoms: Support
    grant: bool = True
    premises: bool = True
    dependencies: bool = True
    path: bool = True


@dataclass(frozen=True)
class Artifact:
    artifact_id: str
    envelope: Envelope
    carrier: str
    branch: str
    parents: Tuple[str, ...]
    observed_reads: Support = frozenset()
    handles: Support = frozenset()
    candidates: Tuple[Justification, ...] = ()
    provenance_complete: bool = True


def restore_artifact(data):
    fields = dict(data)
    fields["envelope"] = Envelope(**fields["envelope"])
    fields["parents"] = tuple(fields["parents"])
    for key in ("handles", "observed_reads"):
        fields[key] = frozenset(map(tuple, fields[key]))
    fields["candidates"] = tuple(
        Justification(**dict(witness, envelope=Envelope(**witness["envelope"]),
                             atoms=frozenset(map(tuple, witness["atoms"]))))
        for witness in fields["candidates"]
    )
    return Artifact(**fields)


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    witness_id: Optional[str] = None


class Mechanism(Protocol):
    """One fresh adapter per run. The scheduler alone owns actual effects and the oracle."""
    mechanism_id: str
    fidelity: str
    ack_kind: str

    def configure_release(self, targets: FrozenSet[str]) -> None: ...
    def configure_readers(self, source_readers, value_readers) -> None: ...
    def observe_read(self, atom: Atom, value: int, agent: str) -> None: ...
    def context_available(self, agent: str) -> bool: ...
    def observe(self, artifact: Artifact) -> None: ...
    def cut(self, root: str, epoch: int) -> None: ...
    def grant(self, atom: Atom) -> None: ...
    def install_barrier(self, root: str, epoch: int) -> None: ...
    def account_channel(self, pending: Tuple[str, ...], known: bool) -> bool: ...
    def channel_snapshot(self, root: str, epoch: int, pending: Tuple[str, ...]) -> Optional[dict]: ...
    def can_ack(self, root: str, epoch: int) -> bool: ...
    def submit(self, artifact: Artifact) -> None: ...
    def deliver(self, artifact: Artifact) -> None: ...
    def decide(self, artifact: Artifact, actual: Envelope) -> Decision: ...
    def effect_committed(self, artifact: Artifact, actual: Envelope, witness_id: Optional[str]) -> None: ...
    def trace_evidence(self, root: str, epoch: int) -> dict: ...
    def quarantine(self, artifact: Artifact) -> list: ...
