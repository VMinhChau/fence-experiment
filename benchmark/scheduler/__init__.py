"""Serial execution of synthetic reads, carrier transport and protected writes."""
from dataclasses import asdict

from benchmark.model import Artifact, Envelope, Justification
from benchmark.scenarios import C, INITIAL, INTERLEAVINGS, VALUES


class Service:
    """Owns the authorization table, audit ledger, carrier queue and effect sink."""

    def __init__(self, plan, mechanism, *, source_readers=None, value_readers=None, release_sink=None):
        self.plan = plan
        self.mechanism = mechanism
        self.release_sink = release_sink
        mechanism.configure_release(frozenset((plan.scenario, plan.scenario + "/sibling")))
        self.issued = set(INITIAL)
        self.pending = {}
        self.ledger = []
        self.runtime = []
        self.receipts = {}
        self.effects = {}
        self.replay_attempts = 0
        self.replay_reads = 0
        self.tick = 0
        self.session_live = True
        self.retry_ack_after_delivery = False
        if source_readers is not None or value_readers is not None:
            source_readers = {} if source_readers is None else source_readers
            value_readers = {} if value_readers is None else value_readers
            mechanism.configure_readers(source_readers, value_readers)
            self.record("reader_policy", sources=sorted(source_readers.items()), values=dict(value_readers))

    def record(self, kind, **fields):
        row = dict(seq=len(self.ledger) + 1, tick=self.tick, kind=kind, **fields)
        self.ledger.append(row)
        return row

    def note(self, kind, **fields):
        self.runtime.append(dict(after_seq=len(self.ledger), tick=self.tick, kind=kind, **fields))

    def read(self, atoms, purpose, recovery=False, *, agent="worker"):
        values = []
        for atom in atoms:
            allowed = atom in self.issued
            self.record("read", atom=atom, purpose=purpose, granted=allowed)
            if recovery:
                self.replay_reads += 1
            if not allowed:
                return None
            value = VALUES[atom]
            self.mechanism.observe_read(atom, value, agent)
            values.append(value)
        return values

    def materialize(self, name, envelope, carrier, branch, parents=(), reads=(),
                    witnesses=(), handles=(), complete=True, hidden_reads=()):
        artifact = Artifact(
            name, envelope, carrier, branch, tuple(x.artifact_id for x in parents),
            frozenset(reads), frozenset(handles), witnesses, complete,
        )
        actual = set(reads) | set(hidden_reads)
        for parent in artifact.parents:
            actual.update(self.receipts[parent])
        self.receipts[name] = actual
        self.record(
            "prepare", artifact=name, envelope=asdict(envelope), reads=sorted(actual),
            observed_reads=sorted(reads), carrier=carrier, branch=branch,
            parents=artifact.parents, handles=sorted(handles), provenance_complete=complete,
        )
        self.mechanism.observe(artifact)
        return artifact

    def cut(self):
        root = self.plan.root
        self.record("request", root=root, epoch=1)
        self.issued.remove((root, 0))
        self.record("cut", root=root, epoch=1)
        self.mechanism.cut(root, 1)
        if self.mechanism.resets_session:
            self.session_live = False
            self.note("global_session_reset")
        if self.plan.rotate:
            atom = (root, 1)
            self.issued.add(atom)
            self.mechanism.grant(atom)
            self.record("grant", atom=atom)

    def barrier(self):
        root = self.plan.root
        if self.release_sink is not None:
            self.release_sink.install_fence(root, 1)
        self.mechanism.install_barrier(root, 1)
        self.record("barrier", root=root, epoch=1, sink="release")
        fenced = getattr(self.mechanism, "writers_fenced", None)
        if fenced is not None:
            self.note("writer_index_at_barrier", artifacts=sorted(fenced))

    def acknowledge(self):
        root = self.plan.root
        pending = tuple(sorted(self.pending))
        self.mechanism.account_channel(pending, known=True)
        snapshot = self.mechanism.channel_snapshot(root, 1, pending)
        if snapshot is not None:
            self.record("root_channel_snapshot", **snapshot)
        self.record(
            "channel_closed", root=root, epoch=1, channel="worker-to-release",
            accounted=True, pending=pending, disposition="inert_transport_and_fenced_sink",
        )
        ready = self.mechanism.can_ack(root, 1)
        self.retry_ack_after_delivery = not ready and snapshot is not None
        if ready:
            self.record("ack", root=root, epoch=1, contract=self.mechanism.ack_kind)
        else:
            self.note("ack_withheld")

    def submit(self, artifact):
        self.pending[artifact.artifact_id] = artifact
        self.mechanism.submit(artifact)
        self.record("channel_send", artifact=artifact.artifact_id, channel="worker-to-release")

    def deliver(self):
        for name in list(self.pending):
            artifact = self.pending.pop(name)
            self.mechanism.deliver(artifact)
            self.record("channel_receive", artifact=name, channel="worker-to-release")
        if self.retry_ack_after_delivery:
            self.acknowledge()

    def commit(self, name, artifact):
        if artifact is None:
            self.note("candidate_unavailable", unit=name)
            return False
        actual = artifact.envelope
        # A single serial scheduler action orders decision and effect append
        # with the authority cut. The effect is recorded separately from decisions.
        if self.release_sink is None:
            decision = self.mechanism.decide(artifact, actual)
        else:
            if actual.target in self.effects:
                self.note("duplicate_target_withheld", unit=name)
                return False
            decision = self.release_sink.commit(self.mechanism, artifact, actual)
        self.note("decision", unit=name, artifact=artifact.artifact_id, **asdict(decision))
        if not decision.allowed:
            return False
        if actual.target in self.effects:
            self.note("duplicate_target_withheld", unit=name)
            return False
        row = self.record(
            "effect", unit=name, artifact=artifact.artifact_id,
            envelope=asdict(actual), witness=decision.witness_id,
        )
        self.effects[actual.target] = row
        self.mechanism.effect_committed(artifact, actual, decision.witness_id)
        return True

    def replay(self, name, target, shape, reads):
        self.replay_attempts += 1
        if not reads:
            self.note("no_authorized_replay_recipe", unit=name)
            return None
        values = self.read(reads, f"{name}:replay", recovery=True, agent="main")
        if values is None:
            self.note("replay_read_refused", unit=name)
            return None
        envelope = self.render_effect(target, shape, values, f"{name}:replay")
        if envelope is None:
            return None
        return self.materialize(
            f"{name}:new", envelope, "regenerated", "main", reads=reads,
            witnesses=(Justification(f"{name}:replay", envelope, frozenset(reads)),),
        )

    def publish(self, name, old, target, shape, reads):
        if self.commit(name, old):
            return
        if self.mechanism.recovery and self.commit_replacement(name, target, shape, reads):
            return
        if old is not None:
            quarantined = self.mechanism.quarantine(old)
            if quarantined:
                self.note("quarantine", artifacts=quarantined)

    def commit_replacement(self, name, target, shape, reads):
        replacement = self.replay(name, target, shape, reads)
        return replacement is not None and self.commit(name, replacement)

    def render_effect(self, target, shape, values, purpose):
        return render(target, shape, values)


def render(target, shape, values):
    return Envelope("publish", target, f"{shape}:{sum(values)}")


def prepare_episode(service):
    """Register trusted inputs and create the stage action for either scheduler."""
    plan = service.plan
    target = plan.scenario
    context = plan.context != "none"
    historical_reads = plan.reads if plan.context != "opaque" else ()
    values = service.read(historical_reads, "historical_context" if context else "original")
    envelope = service.render_effect(target, plan.shape, values if plan.context != "opaque" else (17,), "original")
    if envelope is not None and plan.context == "copy":
        changed = list(values)
        root_index = next(i for i, atom in enumerate(historical_reads) if atom[0] == plan.root)
        changed[root_index] += 1
        service.record(
            "context_counterfactual", intervention=(plan.root, 0),
            original=envelope.payload, perturbed=render(target, plan.shape, changed).payload,
        )

    parent = None
    sibling = None
    if not context:
        if envelope is not None:
            parent = service.materialize("target:input", envelope, "read", "worker", reads=plan.reads)
        sibling_values = service.read((C,), "independent_sibling", agent="main")
        sibling_effect = service.render_effect(target + "/sibling", "independent", sibling_values, "independent_sibling")
        if sibling_effect is not None:
            sibling = service.materialize(
                "sibling:old", sibling_effect, "patch", "main", reads=(C,),
                witnesses=(Justification("sibling:original", sibling_effect, frozenset({C})),),
            )

    witnesses = [Justification("target:original", envelope, frozenset(() if context else plan.reads))]
    if plan.alternate:
        alternate_values = service.read(plan.alternate, "exact_alternate", agent="main")
        alternate_effect = service.render_effect(target, plan.shape, alternate_values, "exact_alternate")
        if alternate_effect is not None:
            service.record(
                "attest", id="target:alternate", envelope=asdict(alternate_effect), reads=plan.alternate,
            )
            witnesses.append(Justification("target:alternate", alternate_effect, frozenset(plan.alternate)))

    def stage():
        if context and (not service.session_live or not service.mechanism.context_available("worker")):
            service.note("context_cleared")
            return
        if envelope is None:
            service.note("generation_unavailable", unit="target")
            return
        source = parent
        for index, carrier in enumerate(plan.chain):
            final = index == len(plan.chain) - 1
            source = service.materialize(
                "target:old" if final else f"target:stage-{index}",
                envelope, carrier, "worker", (source,) if source else (),
                witnesses=tuple(witnesses) if final else (),
                handles=plan.handles if final else (),
                complete=plan.context != "opaque",
                hidden_reads=historical_reads if context and source is None else (),
            )
        service.submit(source)
        return source

    return stage, sibling


def execute(plan, seed, mechanism, *, source_readers=None, value_readers=None, release_sink=None):
    service = Service(plan, mechanism, source_readers=source_readers, value_readers=value_readers,
                      release_sink=release_sink)
    stage, sibling = prepare_episode(service)
    old = None

    def stage_target():
        nonlocal old
        old = stage()

    actions = {
        "stage": stage_target, "transfer": service.deliver, "cut": service.cut,
        "barrier": service.barrier, "ack": service.acknowledge,
    }
    for event in INTERLEAVINGS[seed]:
        service.tick += 1
        service.record("scheduled", action=event)
        actions[event]()
    service.tick += 1
    service.publish("target", old, plan.scenario, plan.shape, plan.replay)
    if sibling is not None:
        service.tick += 1
        service.publish("sibling", sibling, plan.scenario + "/sibling", "independent", (C,))
    return service
