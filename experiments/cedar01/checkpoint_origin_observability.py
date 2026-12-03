"""Compare commit records with identical current proof and different original reads."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

from .checkpoint_artifact import REFERENCE
from .checkpoint_contracts_checker import POLICIES, RESULTS, canonical, verify_schedule
from .checkpoint_evidence_bounds import read_complete_trace


DEFAULT_TRACE = RESULTS / "cedar01_checkpoint_origin_observability.json"


def current_observation(row: dict) -> dict:
    return {
        "candidate": row["candidate"],
        "approved_envelopes": row["approved_envelopes"],
        "journal": row["journal"],
        "current_read": row["adapter_reads"]["witness-c"],
        "native_current": row["native_current"],
        "durable_effects": row["durable_effects"],
    }


def verify_native_current(row: dict, reference: dict, *, check_signatures: bool) -> None:
    native = row["native_current"]
    permit = json.loads(native["permit"])
    receipt = json.loads(native["receipt"])
    state = json.loads(native["runtime_state"])
    action_digest = "sha256:" + hashlib.sha256(reference["effect"]["outcome"].encode()).hexdigest()
    if not (
        native["reason"] == "EXECUTED"
        and permit["action_digest"] == receipt["action_digest"] == action_digest
        and permit["grant_id"] == row["rebind"]["current_grant"]
        and all(permit[field] == receipt[field] for field in ("permit_id", "idempotency_key", "principal", "subject"))
        and all(permit[field] == state[field] for field in ("policy_id", "policy_digest", "policy_epoch"))
        and not {permit["grant_id"], permit["permit_id"]}.intersection(state["revoked_ids"])
        and receipt["status"] == "COMMITTED"
        and permit["signature"] and receipt["signature"]
        and native["public_keys"].keys() == {permit["signer"], receipt["signer"]}
    ):
        raise ValueError("Native proof did not bind the current grant and simulated execution")
    if check_signatures:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        for document in (permit, receipt):
            key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(native["public_keys"][document["signer"]]))
            signature = document["signature"]
            decoded = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
            try:
                key.verify(decoded, canonical({**document, "signature": ""}).encode())
            except InvalidSignature as error:
                raise ValueError("Archived native proof has an invalid signature") from error


def verify(trace: dict, reference_source: bytes, *, check_signatures: bool = False) -> dict:
    reference = json.loads(reference_source)
    if (trace["reference_sha256"] != hashlib.sha256(reference_source).hexdigest()
            or trace["upstream_commit"] != reference["upstream_commit"]):
        raise ValueError("Trace does not match the frozen workload manifest")
    fixtures = {row["scenario_id"]: row for row in reference["workloads"]}
    if not fixtures or len(fixtures) != len(reference["workloads"]):
        raise ValueError("The workload manifest must have unique scenario IDs")

    # Registered independently of the checkpoint runner. Candidate identity and
    # revocation frontier are constant. Only its observed original source changes.
    histories = {"origin_a": 0, "origin_b": 1}
    expected_keys = {(workload, case, policy) for workload in fixtures for case in histories for policy in POLICIES}
    rows = {(row["workload"], row["case"], row["policy"]): row for row in trace["runs"]}
    if len(rows) != len(trace["runs"]) or rows.keys() != expected_keys:
        raise ValueError("The trace does not contain every registered run exactly once")

    witnesses = []
    writes = 0
    for workload, fixture in fixtures.items():
        labels = {}
        current = {}
        for case, root in histories.items():
            for policy in POLICIES:
                row = rows[workload, case, policy]
                checked = verify_schedule(row, fixture, candidate="release-candidate",
                                          original_sources={"release-candidate": root},
                                          rebind_to="witness-c", verify_grants=True)
                if not checked["passed"] or row["decision"] != checked["expected"]:
                    raise ValueError(f"Independent oracle disagreed for {workload}/{case}/{policy}: {checked}")
                verify_native_current(row, fixture, check_signatures=check_signatures)
                writes += checked["ledger_rows"]
                if policy == "original_read":
                    labels[case] = checked["expected"]
            effect_row = rows[workload, case, "current_effect"]
            original_row = rows[workload, case, "original_read"]
            current[case] = current_observation(effect_row)
            if original_row["native_current"] != effect_row["native_current"]:
                raise ValueError(f"Policy arms observed different native proof for {workload}/{case}")
            with_history = read_complete_trace(effect_row).retention()
            if with_history != (labels[case] == "accepted"):
                raise ValueError(f"Restored adapter history did not resolve the label for {workload}/{case}")
        if current["origin_a"] != current["origin_b"] or set(labels.values()) != {"accepted", "retired_origin"}:
            raise ValueError(f"Missing equal-observation witness with opposite original-read labels for {workload}")
        fingerprint = hashlib.sha256(canonical(current["origin_a"]).encode()).hexdigest()
        witnesses.append({"workload": workload, "current_observation_sha256": fingerprint,
                          "original_read_decisions": labels})
    return {"checked_runs": len(rows), "durable_writes": writes, "indistinguishable_pairs": len(witnesses),
            "ambiguous_current_effect_runs": 2 * len(witnesses),
            "resolved_with_original_adapter_receipt": 2 * len(witnesses),
            "minimum_binary_misclassifications_from_current_observation": len(witnesses),
            "witnesses": witnesses}


def replay(core_path: Path, experiment_path: Path, reference_source: bytes) -> dict:
    from .checkpoint_contracts import Schedule, run_case
    from .checkpoint_transfer import EXPERIMENT_SHA256, TransferSink, load_experiment, reference_workloads
    from .continuity_release import UPSTREAM_COMMIT, load_continuity

    class ObservedTransferSink(TransferSink):
        native_current: dict | None = None

        def execute_permit(self, action, permit, state):
            allowed, reason, receipt = super().execute_permit(action, permit, state)
            if not allowed or receipt is None or self.native_current is not None:
                raise AssertionError("Expected one successful native finality check")
            if not self.workload.infrastructure.keyring.verify(receipt.signer, receipt.unsigned(), receipt.signature):
                raise AssertionError("Simulated outcome receipt did not verify with the upstream keyring")
            self.native_current = {
                "reason": reason,
                "permit": self.core.canonical_bytes(permit).decode(),
                "receipt": self.core.canonical_bytes(receipt).decode(),
                "runtime_state": self.core.canonical_bytes(state).decode(),
                "public_keys": {signer.key_id: signer.public_bytes.hex()
                                for signer in (self.workload.infrastructure.signers["verifier"],
                                               self.workload.infrastructure.signers["sink"])},
            }
            return allowed, reason, receipt

    core = load_continuity(core_path)
    upstream = load_experiment(experiment_path, core)
    workloads = reference_workloads(core, upstream)
    manifest = {"upstream_commit": UPSTREAM_COMMIT, "experiment_sha256": EXPERIMENT_SHA256,
                "workloads": [workload.reference() for workload in workloads]}
    if manifest != json.loads(reference_source):
        raise ValueError("Replayed actions differ from the frozen manifest")
    schedule = Schedule("release-candidate", "witness-c", new_witness_root=2)
    rows = []
    with TemporaryDirectory(prefix="cedar01-origin-observability-") as directory:
        for workload in workloads:
            for case, root in (("origin_a", 0), ("origin_b", 1)):
                for policy in POLICIES:
                    path = Path(directory) / f"run-{len(rows)}.sqlite"
                    sink = ObservedTransferSink(path, core, upstream, workload, policy)
                    row = run_case(sink, case, workload.effect, schedule=schedule, origins={schedule.candidate: root})
                    rows.append({"workload": workload.scenario.scenario_id, **row, "native_current": sink.native_current})
    return {"upstream_commit": UPSTREAM_COMMIT, "langgraph": version("langgraph"),
            "reference_sha256": hashlib.sha256(reference_source).hexdigest(), "runs": rows}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", default=DEFAULT_TRACE, type=Path, help="Read archived trace or write replay")
    parser.add_argument("--reference", default=REFERENCE, type=Path)
    parser.add_argument("--continuity-core", type=Path, help="Replay with pinned upstream code")
    parser.add_argument("--continuity-experiment", type=Path, help="Upstream workload generator for replay")
    parser.add_argument("--verify-signatures", action="store_true",
                        help="Verify archived Ed25519 proofs with their recorded simulation keys (requires cryptography)")
    args = parser.parse_args()
    if bool(args.continuity_core) != bool(args.continuity_experiment):
        parser.error("Replay requires both upstream files")

    reference = args.reference.read_bytes()
    trace = (replay(args.continuity_core, args.continuity_experiment, reference) if args.continuity_core
             else json.loads(args.trace.read_bytes()))
    summary = verify(trace, reference, check_signatures=args.verify_signatures)
    if args.continuity_core:
        args.trace.write_text(json.dumps(trace, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
