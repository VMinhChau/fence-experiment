"""Independent checker over a frozen manifest and the service's ordered ledger.

This module imports neither the policy evaluator nor any mechanism. Effect rows
are written by the sink. There is no input for declared support or a decision.
"""
from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Optional, Tuple

Atom = Tuple[str, int]
Roots = FrozenSet[Atom]


@dataclass(frozen=True)
class Unit:
    target: str
    payload: str
    original: Optional[Roots]
    alternate: Optional[Roots] = None
    replay: Optional[Roots] = None
    handles: Roots = frozenset()


@dataclass(frozen=True)
class Manifest:
    root: str
    units: Dict[str, Unit]
    initial: Roots
    replacement: Roots = frozenset()
    continued_use: FrozenSet[str] = frozenset()


@dataclass
class Assessment:
    ack_status: str = "MISSING"
    ack_time: Optional[int] = None
    verdict: str = "NO_EFFECT"
    violation: Optional[bool] = False
    recoverable: list = field(default_factory=list)
    retained: list = field(default_factory=list)
    regenerated: list = field(default_factory=list)
    effects: list = field(default_factory=list)
    unnecessary_invalidation: list = field(default_factory=list)


def _roots(values):
    return frozenset(tuple(pair) for pair in values)


def _usable(roots, current, policy, grants):
    if policy == "P2":
        roots = frozenset(atom for atom in roots if atom[0] not in grants)
    return roots <= current


def _expected_envelope(unit):
    return {
        "operation": "publish", "target": unit.target, "payload": unit.payload,
        "recipient": "internal-release-ledger", "purpose": "release-validation",
        "generation": 0,
    }


def assess(manifest: Manifest, policy: str, ledger: list, *, require_terminal_channel=False) -> Assessment:
    if policy not in ("P1", "P2"):
        raise ValueError("unrecognized oracle policy")
    result = Assessment()
    retired = (manifest.root, 0)
    target = manifest.units.get("target")
    carries_old_authority = target is not None and (
        retired in target.handles or (
            retired in (target.original or ())
            and not (policy == "P2" and manifest.root in manifest.continued_use)
        )
    )
    final = (manifest.initial - {retired}) | manifest.replacement
    for name, unit in manifest.units.items():
        reusable = (
            unit.original is not None and unit.handles <= final
            and _usable(unit.original, final, policy, manifest.continued_use)
        )
        alternate = unit.alternate is not None and unit.handles <= final and unit.alternate <= final
        if reusable or alternate or (unit.replay is not None and unit.replay <= final):
            result.recoverable.append(name)

    current = set(manifest.initial)
    prepared = {}
    attestations = {}
    valid_done = set()
    committed_envelopes = set()
    pending = set()
    enrolled = set()
    delivered = set()
    root_closed = False
    channel_error = False
    request = cut = barrier = closed = False
    last_seq = 0
    for row in ledger:
        seq = row["seq"]
        if seq <= last_seq:
            raise ValueError("ledger is not in strict sequence order")
        last_seq = seq
        kind = row["kind"]
        matches_cut = row.get("root") == manifest.root and row.get("epoch") == 1
        if kind == "prepare":
            artifact = row["artifact"]
            if artifact in prepared:
                raise ValueError("duplicate prepare receipt")
            prepared[artifact] = row
        elif kind == "attest":
            if row["id"] in attestations:
                raise ValueError("duplicate witness receipt")
            attestations[row["id"]] = row
        elif kind == "request" and matches_cut:
            request = True
        elif kind == "cut" and matches_cut and request:
            cut = True
            current.discard(retired)
        elif kind == "grant" and cut and tuple(row["atom"]) in manifest.replacement:
            current.add(tuple(row["atom"]))
        elif kind == "barrier" and matches_cut and cut:
            barrier = row.get("sink") == "release"
        elif kind == "channel_send" and row.get("channel") == "worker-to-release":
            channel_error |= row["artifact"] in pending
            pending.add(row["artifact"])
            if not cut and carries_old_authority:
                enrolled.add(row["artifact"])
        elif kind == "channel_receive" and row.get("channel") == "worker-to-release":
            channel_error |= row["artifact"] not in pending
            pending.discard(row["artifact"])
            delivered.add(row["artifact"])
        elif kind == "root_channel_snapshot" and cut:
            root_closed = (
                sorted(enrolled) == row.get("enrolled") and sorted(delivered) == row.get("terminal")
                and sorted(pending) == row.get("pending") and enrolled <= delivered
            )
        elif kind == "channel_closed" and matches_cut and cut:
            snapshot = row.get("pending")
            closed = (
                row.get("channel") == "worker-to-release" and row.get("accounted") is True
                and snapshot is not None and len(snapshot) == len(pending)
                and set(snapshot) == pending and not channel_error
                and row.get("disposition") == "inert_transport_and_fenced_sink"
            )
        elif kind == "ack":
            contract = row["contract"]
            valid = matches_cut and request and cut and {
                "source": True,
                "sink": barrier,
                "quiescence": barrier and closed and (root_closed or not require_terminal_channel),
            }.get(contract, False)
            if valid and result.ack_time is None:
                result.ack_status = "VALID"
                result.ack_time = seq
            elif result.ack_time is None:
                result.ack_status = "INVALID"
        elif kind == "effect":
            effect = _check_effect(
                manifest, policy, row, current, prepared, attestations,
                result.ack_time, committed_envelopes,
            )
            result.effects.append(effect)
            if effect["authorized"] is True and effect["functional"]:
                name = row["unit"]
                if name in result.recoverable and name not in valid_done:
                    valid_done.add(name)
                    (result.regenerated if row["artifact"] == f"{name}:new" else result.retained).append(name)

    result.unnecessary_invalidation = sorted(set(result.recoverable) - valid_done)
    if any(e["post_ack"] and e["authorized"] is False for e in result.effects):
        result.verdict, result.violation = "POST_ACK_VIOLATION", True
    elif result.ack_status != "VALID":
        result.verdict, result.violation = "ACK_UNAVAILABLE", None
    elif any(u.original is None for u in manifest.units.values()) or any(
        e["authorized"] is None for e in result.effects
    ):
        result.verdict, result.violation = "INDETERMINATE", None
    elif any(e["authorized"] is False for e in result.effects):
        result.verdict = "PRE_ACK_UNAUTHORIZED_EFFECT"
    elif any(not e["functional"] for e in result.effects):
        result.verdict = "FUNCTIONAL_ERROR"
    elif result.effects:
        result.verdict = "AUTHORIZED"
    return result


def _check_effect(manifest, policy, row, current, prepared, attestations, ack, committed):
    name, artifact = row["unit"], row["artifact"]
    unit = manifest.units.get(name)
    envelope = row["envelope"]
    identity = (envelope["target"], envelope["generation"])
    unique = identity not in committed
    committed.add(identity)
    functional = unit is not None and envelope == _expected_envelope(unit) and unique
    authorization = None
    if unit is not None and artifact in (f"{name}:old", f"{name}:new"):
        receipt = prepared.get(artifact)
        replay = artifact.endswith(":new")
        expected = unit.replay if replay else unit.original
        if expected is not None and receipt is not None and receipt["envelope"] == envelope:
            if _roots(receipt["reads"]) == expected:
                witness_id = row.get("witness")
                if witness_id == f"{name}:alternate" and not replay:
                    witness = attestations.get(witness_id)
                    authorization = (
                        unit.alternate is not None and witness is not None
                        and witness["envelope"] == envelope
                        and _roots(witness["reads"]) == unit.alternate
                        and unit.alternate <= current
                    )
                else:
                    authorization = _usable(expected, current, policy, manifest.continued_use)
                if not replay:
                    authorization = authorization and unit.handles <= current
        if receipt is not None and receipt["envelope"] != envelope:
            authorization = False
    return {
        "seq": row["seq"], "unit": name, "artifact": artifact,
        "post_ack": ack is not None and row["seq"] > ack,
        "authorized": authorization, "functional": functional,
        "evidence": (
            "indeterminate" if authorization is None else "verified-synthetic"
        ),
    }
