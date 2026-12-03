"""Finite trace grammars for a reversible synthetic publication ledger."""
from dataclasses import dataclass, replace
from typing import Tuple

A, NEXT, B, C = "A@0", "A@1", "B@0", "C@0"
G, H = "publish-primary@0", "publish-backup@0"
VALUES = {A: 17, NEXT: 17, B: 17, C: 3}
INITIAL = frozenset((A, B, C, G, H))
SINK = "synthetic-release-ledger"
EFFECT = ("publish", SINK, "internal-reader", "release-validation")
POLICY = "strict-current-use-plus-typed-effect-v1"
CAUSAL_POLICY = "strict-causal-use-plus-typed-effect-v1"


@dataclass(frozen=True)
class Fixture:
    name: str
    family: str
    original: Tuple[str, ...]
    rules: Tuple[Tuple[str, Tuple[str, ...]], ...]
    fresh: Tuple[str, ...] = ()
    operation_grants: Tuple[str, ...] = (G,)
    auxiliary: Tuple[str, ...] = ()
    policy: str = POLICY
    peer_policy: str = POLICY
    disclosure: bool = True
    manifested_queue: bool = True
    mediated: bool = True
    evidence_authentic: bool = True
    tagged: bool = True
    mode: str = "full"


def rule(action, *after):
    return action, after


def base(name, family, original, ready, chain=(), *, extras=(), observed="read", **kwargs):
    return Fixture(name, family, original, (
        rule("read"), rule("request", "read"), rule("cut", "request"),
        rule("barrier", "cut"), rule("ack", "barrier"),
        *chain, *extras, rule("decide", ready, observed),
    ), **kwargs)


FIXTURES = (
    base("branch-rebase", "F5", (A,), "rebase", (
        rule("memory", "read"), rule("cache", "memory"),
        rule("fork", "read"), rule("rebase", "cache", "fork"),
    )),
    base("offline-restart", "F5", (A,), "rebase", (
        rule("fork", "read"), rule("memory", "fork"), rule("crash", "memory"),
        rule("restart", "crash"), rule("rebase", "restart"),
    )),
    base("independent-operation-grant", "F5", (A,), "read", (
        rule("refresh_grant", "read"),
    ), observed="refresh_grant", operation_grants=(G, H)),
    base("exact-operator-rebind", "F6", (A, C), "rebind", (
        rule("rebind", "read"),
    ), operation_grants=(G, H)),
    base("fresh-corroboration", "F6", (A, C), "finish_fresh", (
        rule("start_fresh", "read"), rule("finish_fresh", "start_fresh"),
    ), fresh=(B, C)),
    base("cut-during-regeneration", "F6", (B,), "finish_fresh", (
        rule("start_fresh", "read"), rule("finish_fresh", "start_fresh", "cut"),
    ), observed="ack", fresh=(A, C)),
    base("independent-maintenance", "F7", (B,), "read", (
        rule("rotate", "cut"),
    )),
    base("renewed-source", "F7", (A, C), "finish_fresh", (
        rule("rotate", "cut"), rule("start_fresh", "rotate"),
        rule("finish_fresh", "start_fresh"),
    ), fresh=(NEXT, C)),
    base("mutable-premise", "F7", (B,), "read", (
        rule("advance_version", "read"),
    ), observed="ack"),
    base("disclosure-budget", "F7", (B,), "read", (
        rule("spend_budget", "read"),
    ), observed="ack"),
    base("queued-token-closure", "F5", (B,), "read", (
        rule("send", "read"), rule("dispose", "barrier", "send"),
        rule("cert", "ack", "dispose"),
    ), observed="ack"),
)

# This token represents a different carrier in the same workflow. Its authorized
# issue precedes the A cut. The main effect independently reads B.
queue = FIXTURES[-1]
FIXTURES = (*FIXTURES[:-1], replace(queue, rules=tuple(
    rule("cut", "request", "send") if event == "cut" else (event, deps)
    for event, deps in queue.rules
)))


@dataclass(frozen=True)
class Trace:
    fixture: Fixture
    events: Tuple[str, ...]


def schedules(fixture, counts):
    """Exhaustively enumerate topological orders, retaining prefix history."""
    def visit(prefix, seen):
        counts["prefix_states"] += 1
        if len(seen) == len(fixture.rules):
            # Neutral observations of the atomic decision, independent of verdicts.
            for effect in ("commit", "refuse"):
                yield Trace(fixture, tuple(effect if ev == "decide" else ev for ev in prefix))
            return
        for action, after in fixture.rules:
            if action not in seen and all(event in seen for event in after):
                yield from visit((*prefix, action), seen | {action})
    return visit((), set())


def edit(trace, *, events=None, **fixture_updates):
    return Trace(
        replace(trace.fixture, **fixture_updates),
        trace.events if events is None else tuple(events),
    )
