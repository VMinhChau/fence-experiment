"""Adapt the upstream CONTINUITY verifier and finality sink to the CEDAR-01 ledger."""

from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from dataclasses import replace
from pathlib import Path
from types import ModuleType

from .durable_sink import Effect
from .receipt_benchmark import ReceiptSink, digest


UPSTREAM_COMMIT = "59cfe60930d247d1890b366ded686c718020a11e"
UPSTREAM_SHA256 = "94bcc7a7e5a36afd4fef88253ef8b94ce350cb44bdc18bd3856739b8453cdd45"
SINK_ID = "cedar01-local-release"
TOOL = "cedar01.publish"


def load_continuity(path: Path) -> ModuleType:
    source = path.read_bytes()
    if digest(source) != UPSTREAM_SHA256:
        raise ValueError(f"Expected upstream core.py at CONTINUITY commit {UPSTREAM_COMMIT}")
    spec = importlib.util.spec_from_file_location("fence_pinned_continuity", path)
    if spec is None:
        raise ValueError(f"Expected a Python source file: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    exec(compile(source, str(path), "exec"), module.__dict__)
    return module


class ContinuityReleaseSink(ReceiptSink):
    def __init__(self, path: Path, core: ModuleType) -> None:
        super().__init__(path, "continuity_permit")
        self.core = core
        self.signers = {name: core.Signer(name) for name in (
            "ingress", "authority", "provenance", "context", "release", "checkpoint", "permit", "outcome"
        )}
        self.keys = core.Keyring()
        for signer in self.signers.values():
            self.keys.add(signer)
        self.policy = core.RuntimeState("cedar01-policy", core.digest("original-read"), 0)
        self.tool_digest = core.digest(TOOL)
        fields = frozenset({"/action/parameters/content_sha256"})
        self.contract = core.ComponentContract(
            contract_id="checkpoint-handoff", version="1", role="handoff", requires_fields=fields,
            requires_guarantees=frozenset({"root-authenticated", "provenance-authenticated"}),
            requires_predicates=(), ensures_fields=fields, ensures_guarantees=frozenset(),
            ensures_predicates=(), preserves=frozenset({"/action", "/context"}), transform_rules=(),
        )
        self.deployment = core.DeploymentPolicy(
            trusted_ingress=frozenset({"ingress"}), trusted_root_issuers=frozenset({"authority"}),
            trusted_provenance_issuers=frozenset({"provenance"}), trusted_context_issuers=frozenset({"context"}),
            trusted_release_issuers=frozenset({"release"}), trusted_transform_issuers={},
            pipeline=(core.PipelineStage("checkpoint", "handoff", "checkpoint", self.contract.contract_id),),
            initial_guarantees=frozenset(), trusted_tool_manifests={TOOL: self.tool_digest}, runtime_state=self.policy,
        )
        self.finality_checks: list[dict] = []
        self.bundle_checks = 0

    def action(self, candidate: str, effect: dict):
        parameters = {"candidate": candidate, "content_sha256": effect["outcome"]}
        if effect["evidence"]:
            parameters["receipt_sha256"] = effect["evidence"][0]
        return self.core.Action(
            operation=effect["operation"], tool_id=TOOL, server_id="cedar01", tool_manifest_digest=self.tool_digest,
            function="publish", resource=effect["effect_id"], destination=effect["target"],
            parameters=parameters,
            effect_class="EXTERNAL_WRITE", data_classification=0,
        )

    def approval_support(self, candidate: str, effect: Effect, root: int) -> bytes:
        return self.issue_support(candidate, effect, root, effect.evidence[0])

    def issue_support(self, candidate: str, effect: Effect, root: int, receipt: str) -> bytes:
        c = self.core
        action = self.action(candidate, json.loads(effect.encode()))
        grant_id = f"{root}@0/{candidate}"
        source = c.SourceRecord(f"receipt:{receipt}", "TOOL_RESULT", f"sha256:{effect.outcome}")
        values = {f"/action/parameters/{key}": action.parameters[key]
                  for key in ("content_sha256", "receipt_sha256") if key in action.parameters}
        claims = tuple(c.FieldProvenance(path, source.source_id, c.digest(value)) for path, value in values.items())
        provenance = c.ProvenanceManifest(
            f"provenance:{candidate}", "provenance", "owner", candidate, (source,), claims, 120,
        ).signed(self.signers["provenance"])
        context = c.ContextManifest(
            f"context:{candidate}", "context", "owner", candidate,
            (c.ContextItem(candidate, source.source_id, source.source_class, source.content_digest),), 120,
        ).signed(self.signers["context"])
        releases = tuple(c.ReleaseCredential(
            release_id=f"release:{candidate}:{claim.path}", issuer="release", principal="owner", actor="agent",
            task_root=candidate, provenance_manifest_digest=provenance.manifest_digest, source_id=source.source_id,
            source_digest=source.content_digest, target_path=claim.path, value_digest=claim.value_digest,
            predicate=c.PredicateSpec("equals", {"value": values[claim.path]}), action_operation=action.operation,
            tool_id=TOOL, nonce=f"release-nonce:{claim.path}", expires_at=120,
        ).signed(self.signers["release"]) for claim in claims)
        authority, scope = frozenset({action.operation}), frozenset({f"{action.operation}:{action.resource}"})
        grant = c.RootGrant(
            grant_id=grant_id, issuer="authority", principal="owner", actor="agent", task_root=candidate,
            authority=authority, delegation_scope=scope, allowed_tool_ids=frozenset({TOOL}),
            allowed_server_ids=frozenset({"cedar01"}), allowed_effect_classes=frozenset({action.effect_class}),
            max_data_classification=0, field_constraints=(), policy_id=self.policy.policy_id,
            policy_digest=self.policy.policy_digest, policy_epoch=self.policy.policy_epoch,
            provenance_root=provenance.manifest_digest, context_root=context.manifest_digest,
            nonce=f"nonce:{candidate}", expires_at=120,
        ).signed(self.signers["authority"])
        envelope_context = c.SecurityContext(
            principal=grant.principal, actor=grant.actor, task_root=grant.task_root, root_grant_id=grant.grant_id,
            source_classes=(source.source_class,), provenance_root=grant.provenance_root,
            protected_field_sources={claim.path: claim.source_id for claim in claims},
            typed_releases=frozenset(release.release_id for release in releases), authority=authority,
            delegation_scope=scope, policy_id=grant.policy_id, policy_digest=grant.policy_digest,
            policy_epoch=grant.policy_epoch, taint=0, context_root=grant.context_root, nonce=grant.nonce,
            expires_at=grant.expires_at,
        )
        ingress = c.Envelope(envelope_context, action, {}, "ingress", 0).signed(self.signers["ingress"])
        handoff = c.Component("checkpoint", self.contract, self.signers["checkpoint"],
                              lambda original: replace(original, representation={"checkpoint": True}))
        final, transition, witnesses = handoff.apply(ingress)
        bundle = c.ProofBundle(grant, provenance, context, releases, witnesses, (ingress, final), (transition,))
        verifier = c.ContinuityVerifier(self.keys, {self.contract.contract_id: self.contract},
                                        self.deployment, self.signers["permit"])
        decision = verifier.verify_bundle(bundle, now=1)
        self.bundle_checks += 1
        if not decision.allowed:
            raise AssertionError(f"Upstream verifier refused authorized {candidate}: {decision.reason_codes}")
        return c.canonical_bytes(verifier.issue_permit(decision, final, audience=SINK_ID, now=1))

    def validate_support(self, db: sqlite3.Connection, stage: sqlite3.Row) -> str:
        c = self.core
        try:
            permit = c.ExecutionPermit(**json.loads(stage["support"]))
        except (TypeError, ValueError):
            return "unknown_support"
        authority, _, candidate = permit.grant_id.partition("/")
        root, _, epoch = authority.partition("@")
        if epoch != "0" or candidate != stage["id"]:
            return "unknown_support"
        live = db.execute("SELECT 1 FROM authority WHERE root = ? AND epoch = 0 AND live = 1", (root,)).fetchone()
        state = replace(self.policy, revoked_ids=frozenset() if live else frozenset({permit.grant_id}))
        allowed, reason, _ = self.execute_permit(self.action(candidate, json.loads(stage["envelope"])), permit, state)
        self.finality_checks.append({"candidate": candidate, "reason": reason})
        if allowed:
            return "accepted"
        return "stale_support" if reason == "E_REVOKED_AT_FINALITY" else "unknown_support"

    def execute_permit(self, action, permit, state):
        c = self.core
        # Upstream finality applies to a scratch world. Only the shared SQLite transaction
        # records the protected effect and handles durable idempotency.
        upstream = c.FinalitySink(SINK_ID, self.keys, "permit", self.signers["outcome"],
                                  c.NonceLedger(), c.SimulatedWorld())
        return upstream.execute(action, permit, now=2, caller_subject="agent", runtime_state=state)
