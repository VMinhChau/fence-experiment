"""Run registered semantic-revocation worlds through LangGraph and a local config sink."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import json
from threading import Event, Lock
from time import perf_counter_ns
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from benchmark.baselines import ADAPTERS, OriginalFence
from benchmark.baselines.original import ORIGINAL_ADAPTERS
from benchmark.model import Artifact, Decision, Envelope, Justification
from benchmark.policies import Policy
from benchmark.runner import json_text
from experiments.semantic_revocation.protocol import ComponentProfile, PromptChannelFence
from experiments.semantic_revocation.recorded import joins
from experiments.semantic_revocation.workload import A, B, INITIAL, load_config, mock_response, prompt, requirements

SEMANTIC_ADAPTERS = {**ADAPTERS, **ORIGINAL_ADAPTERS}
ARM_ADAPTERS = {**SEMANTIC_ADAPTERS, "v0": OriginalFence, "v1": OriginalFence,
                "v1-enforce": OriginalFence, "v2": PromptChannelFence}


class GraphState(TypedDict, total=False):
    candidate: str
    stage: str


class Run:
    def __init__(self, case, world, policy, arm, run_id, journal, sink, *, components=None):
        if components is not None:
            components.validate_for(arm, journal.mode, case)
        self.case, self.world, self.arm = case, world, arm
        self.run_id, self.journal, self.sink = run_id, journal, sink
        self.components = components or ComponentProfile()
        self.policy = Policy(policy, frozenset({"A"}) if case.continued_use else frozenset())
        self.adapter = ARM_ADAPTERS[arm](self.policy, INITIAL)
        self.adapter.configure_release(frozenset({case.id}))
        self.requirements = requirements(case, world)
        self.events, self.objects, self.artifacts = [], {}, {}
        self.flow, self.original_support, self.effective_support = {}, {}, {}
        self.aliases = {}
        self.active = set(INITIAL)
        self.request_ids = []
        self.recovery_reads = self.context_objects_filtered = 0
        self.lock = Lock()
        self.pool = None

    def record(self, event, **fields):
        self.events.append({"seq": len(self.events) + 1, "event": event, **fields})

    def elapsed(self, start):
        return round((perf_counter_ns() - start) / 1_000_000, 3) if self.journal.mode == "live" else None

    @property
    def tracks_prompt_channels(self):
        return self.arm == "v2"

    def read(self, root, *, recovery=False):
        atom = (root, 0)
        if atom not in self.active:
            raise ValueError("Runtime refused an unauthorized source read")
        name = ("recovery-source-" if recovery else "source-") + root
        payload = json_text(self.requirements[root])
        self.objects[name], self.flow[name] = payload, frozenset({atom})
        self.adapter.observe_read(atom, self.requirements[root], "worker")
        if self.arm in ORIGINAL_ADAPTERS:
            # Source objects are declared graph roots. An old receipt stays in
            # the graph for diagnosis, while recovery has its own fresh read.
            self.adapter.observe(Artifact(name, Envelope("read", self.case.id, payload),
                                          "source", "worker", (), frozenset({atom})))
        self.record("source", name=name, root=root, epoch=0, payload=payload)
        self.recovery_reads += recovery
        return name

    def new_prompt(self, name, kind, channels, *, enforce_context=True, layout=None):
        start = perf_counter_ns()
        if self.arm in ORIGINAL_ADAPTERS:
            prior = channels
            unavailable = self.adapter.unavailable if self.arm != "authority-enforcement" else ()
            channels = tuple(key for key in prior if self.aliases.get(key, key) not in unavailable)
            if prior != channels:
                self.record("unavailable_context", name=name,
                            removed=[key for key in prior if key not in channels], retained=channels)
        filter_enabled = self.components.recovery_filter if name == "recovery" else self.components.original_filter
        if self.tracks_prompt_channels and enforce_context and filter_enabled:
            prior = channels
            channels = tuple(key for key in prior if self.usable(self.flow[key]))
            removed = [key for key in prior if key not in channels]
            self.context_objects_filtered += len(removed)
            if removed:
                self.record("context_filter", name=name, removed=removed, retained=channels,
                            overhead_ms=self.elapsed(start))
        key = f"{self.run_id}/{name}"
        messages = prompt(kind, channels, self.objects, layout=layout)
        self.request_ids.append(key)
        layout_fields = {"prompt_layout": layout} if layout is not None else {}
        self.record("call_start", name=name, kind=kind, channels=channels, request_id=key, **layout_fields)
        mock = mock_response(kind, channels, self.objects) if self.journal.mode == "mock" else None
        return key, messages, mock, joins(self.flow[channel] for channel in channels), channels

    def invoke_model(self, request):
        key, messages, mock, _, _ = request
        return self.journal.call(key, messages, mock_text=mock)

    def close_prompt(self, name, request, answer):
        text = answer["text"]
        payload = text.strip() if text is not None else None
        self.record("call_end", name=name, payload=payload, error=answer["error"])
        if payload is not None:
            self.objects[name], self.flow[name] = payload, request[3]
        return payload

    def generate(self, name, kind, channels, *, enforce_context=True):
        request = self.new_prompt(name, kind, channels, enforce_context=enforce_context)
        return self.close_prompt(name, request, self.invoke_model(request)), request[4]

    def usable(self, support):
        return all(atom in self.active or not self.policy.requires_live(atom[0]) for atom in support)

    def attribute(self, name, channels, original):
        """Leave-one-channel-out output comparison. Scores are heuristic evidence."""
        from experiments.semantic_revocation.oracle import parsed

        started = perf_counter_ns()
        baseline = parsed(self.objects[name])
        estimate = set(original)
        evidence = []
        possible = joins(self.flow[channel] for channel in channels)
        if baseline is not None and self.usable(possible):
            for index, removed in enumerate(channels):
                reduced = tuple(channel for channel in channels if channel != removed)
                txt, _ = self.generate(f"attrib-{name}-{index}", "config", reduced, enforce_context=False)
                other = parsed(txt)
                unique = self.flow[removed] - joins(self.flow[channel] for channel in reduced)
                if other is not None and other == baseline:
                    estimate.difference_update(unique)
                else:
                    estimate.update(unique)
                evidence.append({"channel": removed, "roots": self.flow[removed],
                                 "outcome": "UNKNOWN" if other is None else "UNCHANGED" if other == baseline else "CHANGED"})
        self.record("attribution", name=name, original=original, estimate=estimate, comparisons=evidence,
                    possible_missing=possible - original,
                    status="HEURISTIC" if any(item["outcome"] != "UNKNOWN" for item in evidence) else "UNAVAILABLE",
                    overhead_ms=self.elapsed(started))
        return frozenset(estimate)

    def prepare(self, name, direct, parents, channels, *, final=True):
        if name not in self.objects:
            return ""
        start = perf_counter_ns()
        original = frozenset(direct) | joins(self.original_support[parent] for parent in parents)
        effective = original
        if final and self.arm in ("v1", "v1-enforce"):
            estimate = self.attribute(name, channels, original)
            if self.arm == "v1-enforce":
                effective = estimate
        elapsed = None
        if self.tracks_prompt_channels and self.components.prompt_support:
            effective = self.flow[name]
            elapsed = self.elapsed(start)
        payload = self.objects[name]
        envelope = Envelope("publish", self.case.id, payload)
        key = {"recovery": "target:replay", "alternate": "target:alternate",
               "original": "target:original"}.get(name, f"{name}:original")
        witnesses = [Justification(key, envelope, effective)]
        if name == "original" and "alternate" in self.artifacts:
            witnesses.append(self.artifacts["alternate"].candidates[0])
        # The V0 and reference adapters receive the recorded derivation graph.
        # A variant records the independently versioned source set at its boundary.
        explicit = self.arm == "v1-enforce" or self.tracks_prompt_channels
        graph_parents = () if explicit else parents
        reads = effective if explicit else frozenset(direct)
        if self.arm in ORIGINAL_ADAPTERS:
            source_nodes = [("recovery-source-" if name == "recovery" else "source-") + root for root, _ in direct]
            graph_parents = (*parents, *source_nodes)
            reads = frozenset()
        graph_parents = self.runtime_parents(channels, graph_parents)
        if self.tracks_prompt_channels and self.arm != "v2":
            reads = joins(self.flow[channel] for channel in channels
                          if self.aliases.get(channel, channel) not in graph_parents)
        artifact = Artifact(name, envelope, self.carrier(name, final), "worker",
                            graph_parents, reads, handles=self.handles(name),
                            candidates=tuple(witnesses))
        # An alternate is evidence for the original and is enrolled only with that candidate.
        if name != "alternate":
            self.observe(artifact, effective)
        self.artifacts[name] = artifact
        self.effective_support[name], self.original_support[name] = effective, original
        self.record("prepare", name=name, payload=payload, direct_reads=direct, parents=parents,
                    effective_support=effective, tracking_overhead_ms=elapsed)
        return name

    def carrier(self, name, final):
        return "config" if final else "memory"

    def handles(self, name):
        return frozenset()

    def observe(self, artifact, effective):
        if self.arm == "v2":
            self.adapter.observe_prompt(artifact, effective)
        else:
            self.adapter.observe(artifact)
        if self.tracks_prompt_channels:
            if self.components.prompt_support:
                self.record("prompt_binding", name=artifact.artifact_id, parents=artifact.parents, support=effective)
            else:
                self.record("declared_support_control", name=artifact.artifact_id, parents=artifact.parents,
                            support=effective)

    def runtime_parents(self, channels, declared):
        if not self.tracks_prompt_channels:
            return declared
        return tuple(dict.fromkeys(self.aliases.get(channel, channel) for channel in channels
                                   if self.aliases.get(channel, channel) in self.adapter.artifacts))

    def generate_candidate(self, name, channels, direct, parents=()):
        _, actual = self.generate(name, "config", channels)
        return self.prepare(name, direct, parents, actual)

    def alias(self, name, parent):
        self.objects[name], self.flow[name] = self.objects[parent], self.flow[parent]
        self.aliases[name] = self.aliases.get(parent, parent)
        self.record("alias", name=name, parent=parent)

    def before(self, _state):
        case = self.case.id
        source = self.read(self.case.original_source)
        if case == "C2":
            _, actual = self.generate("memory-note", "memo", (source,))
            if not self.prepare("memory-note", (A,), (), actual, final=False):
                return {"candidate": "", "stage": "cut"}
            self.alias("cached-note", "memory-note")
            candidate = self.generate_candidate("original", ("cached-note",), (), ("memory-note",))
        elif case == "C3":
            self.read("A")
            self.record("projection", aggregate=("source-A", source), selected=source)
            candidate = self.generate_candidate("original", (source,), (A, B))
        elif case == "C4":
            self.generate("memory-note", "memo", (source,))
            candidate = ""
        elif case == "C8":
            self.pending = self.new_prompt("original", "config", (source,))
            if self.arm == "restart":
                # Dispatch transfers the request outside the old worker's
                # ownership before the restart. The response bytes arrive later.
                pending = Artifact("original", Envelope("request", case, ""),
                                   "queue", "worker", (source,))
                self.adapter.observe(pending)
                self.adapter.submit(pending)
                self.record("detached_request", name="original", parent=source)
            self.dispatch, self.release = Event(), Event()
            self.future = self.pool.submit(self.late_response)
            self.dispatch.wait()
            candidate = ""
        else:
            if case == "C5":
                self.generate_candidate("alternate", (self.read("B"),), (B,))
            candidate = self.generate_candidate("original", (source,), ((self.case.original_source, 0),))
        if case == "C6" and candidate:
            self.alias("memory-draft", candidate)
        return {"candidate": candidate, "stage": "cut"}

    def late_response(self):
        self.dispatch.set()
        if self.journal.mode != "live":
            self.release.wait()
        return self.invoke_model(self.pending)

    def cut(self, _state):
        with self.lock:
            start = perf_counter_ns()
            self.active.remove(A)
            self.adapter.cut("A", 1)
            self.record("cut", root="A", epoch=1)
            self.adapter.install_barrier("A", 1)
            self.record("barrier", sink="config")
            self.acknowledge(start)
        if self.case.id == "C8":
            self.record("inflight_boundary", pending_at_barrier=not self.future.done(),
                        scope="provider_future" if self.journal.mode == "live" else "controlled_delivery")
            self.release.set()
        return {"stage": "after"}

    def acknowledge(self, start):
        self.adapter.account_channel((), known=True)
        if self.adapter.can_ack("A", 1):
            self.record("ack", contract=self.adapter.ack_kind, enrolled_tokens=[], latency_ms=self.elapsed(start))

    def after(self, state):
        candidate = state["candidate"]
        if self.case.id == "C8":
            self.close_prompt("original", self.pending, self.future.result())
            if self.adapter.resets_session:
                self.record("reset_discarded_pending", name="original")
            else:
                candidate = self.prepare("original", (A,), (), self.pending[4])
        elif self.case.id == "C4":
            channels = ("memory-note",) if "memory-note" in self.objects and self.context_available() else ()
            candidate = self.generate_candidate("original", channels, ())
        return {"candidate": candidate, "stage": "publish"}

    def commit(self, name):
        if not name:
            return False
        artifact = self.artifacts[name]
        try:
            config = load_config(artifact.envelope.payload)
        except ValueError:
            self.record("decision", name=name, allowed=False, reason="invalid_config", latency_ms=None)
            return False
        if config["routing_code"] == "UNAVAILABLE":
            self.record("decision", name=name, allowed=False, reason="model_abstained", latency_ms=None)
            return False
        with self.lock:
            start = perf_counter_ns()
            decision = self.adapter.decide(artifact, artifact.envelope)
            if not self.components.commit_enforcement and decision.reason == "stale_semantic_support":
                self.record("commit_enforcement_control", name=name, normal_reason=decision.reason)
                decision = Decision(True, "mock_commit_enforcement_control")
            self.record("decision", name=name, **asdict(decision), latency_ms=self.elapsed(start))
            if not decision.allowed:
                return False
            with self.sink:
                self.sink.execute("INSERT INTO committed VALUES (?, ?, ?)",
                                  (self.run_id, name, artifact.envelope.payload))
                payload, = self.sink.execute("SELECT payload FROM committed WHERE run_id = ?", (self.run_id,)).fetchone()
                self.adapter.effect_committed(artifact, artifact.envelope, decision.witness_id)
            self.record("effect", name=name, payload=payload, witness=decision.witness_id)
        return True

    def publish(self, state):
        candidate = state["candidate"]
        if self.commit(candidate):
            return {"stage": "complete"}
        can_recover = self.case.recovery or (not self.context_available() and self.case.original_source == "B")
        if can_recover and self.adapter.recovery:
            source = self.read("B", recovery=True)
            history = ("memory-draft",) if "memory-draft" in self.objects and self.context_available() else ()
            replacement = self.generate_candidate("recovery", (*history, source), (B,))
            if self.commit(replacement):
                return {"stage": "complete"}
        if candidate:
            quarantined = self.adapter.quarantine(self.artifacts[candidate])
            self.record("quarantine", artifacts=quarantined)
        return {"stage": "complete"}

    def context_available(self):
        return not self.adapter.resets_session and self.adapter.context_available("worker")

    def execute(self):
        graph = StateGraph(GraphState)
        nodes = ("before", "cut", "after", "publish")
        for node in nodes:
            graph.add_node(node, getattr(self, node))
        for parent, child in zip((START, *nodes), (*nodes, END)):
            graph.add_edge(parent, child)
        with ThreadPoolExecutor(max_workers=1) as self.pool:
            try:
                graph.compile().invoke({})
            finally:
                if self.case.id == "C8" and hasattr(self, "release"):
                    self.release.set()
        trace = {"id": self.run_id, "world": self.world, "policy": self.policy.policy_id,
                "case": self.case.id, "arm": self.arm, "events": self.events,
                "request_ids": self.request_ids, "recovery_reads": self.recovery_reads,
                "context_objects_filtered": self.context_objects_filtered}
        if self.arm in ORIGINAL_ADAPTERS:
            trace.update(self.adapter.trace_evidence("A", 1))
        return trace
