"""Support-selection policies evaluated at the same modeled sink."""

from __future__ import annotations

from experiments.claim_provenance.fixtures import Observation


def artifact_union(observation: Observation) -> tuple[str, ...]:
    return observation.read_ids


def declared_or_union(observation: Observation) -> tuple[str, ...]:
    if observation.declared_ids is None:
        return artifact_union(observation)
    return observation.declared_ids


BASELINES = {
    "artifact_union": artifact_union,
    "declared_or_union": declared_or_union,
}
