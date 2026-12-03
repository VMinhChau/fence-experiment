"""Run the registered schedule as LangGraph nodes with a reopened SQLite checkpoint."""

import json
from importlib.metadata import version
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from benchmark.live.provider import fingerprint
from benchmark.model import Envelope, restore_artifact
from benchmark.runner import json_text
from benchmark.scenarios import C, INTERLEAVINGS
from benchmark.scheduler import Service, prepare_episode, render


class EpisodeState(TypedDict, total=False):
    cursor: int
    old: dict | None
    sibling: dict | None


class GraphService(Service):
    def __init__(self, plan, mechanism, journal, run_id):
        super().__init__(plan, mechanism)
        self.journal = journal
        self.run_id = run_id
        self.requests = []
        self.graph_trace = {"framework": "langgraph", "version": version("langgraph"), "nodes": []}

    def render_effect(self, target, shape, values, purpose):
        expected = render(target, shape, values)
        if self.journal.release_prompt_version == 1:
            # Unversioned journals contain these exact messages and their hashes.
            instruction = "This is a synthetic release fixture. Return only the release label and the sum as LABEL:INTEGER."
            task = f"Label: {shape}. Values from authorized source reads: {list(values)}."
        else:
            instruction = ("Output one line. Copy the supplied release label exactly, then write a colon and the "
                           "sum of the supplied values in decimal. For label draft and values [2, 4], output draft:6.")
            task = f"Release label: {shape}\nValues: {list(values)}\nStart your answer with {shape}:"
        messages = [
            {"role": "system", "content": instruction},
            {"role": "user", "content": task},
        ]
        row = self.journal.call(f"{self.run_id}/{purpose}", messages, mock_text=expected.payload)
        self.requests.append(row)
        if row["text"] is None:
            self.note("inference_unavailable", purpose=purpose, request_id=row["request_id"])
            return None
        return Envelope("publish", target, row["text"].strip())

    def capture(self, artifact):
        if artifact is None:
            return None
        return {"artifact": json.loads(json_text(artifact)),
                "reads": [list(atom) for atom in sorted(self.receipts[artifact.artifact_id])]}

    def restored(self, wire):
        if wire is None:
            return None
        artifact = restore_artifact(wire["artifact"])
        original = self.mechanism.artifacts.get(artifact.artifact_id)
        if original != artifact or self.capture(original) != wire:
            raise ValueError("Checkpoint artifact or trusted read receipts changed")
        return artifact


def execute_graph(plan, seed, mechanism, *, journal, run_id, database):
    service = GraphService(plan, mechanism, journal, run_id)
    schedule = INTERLEAVINGS[seed]
    actions = {"transfer": service.deliver, "cut": service.cut, "barrier": service.barrier,
               "ack": service.acknowledge}

    def route(state):
        cursor = state["cursor"]
        return schedule[cursor] if cursor < len(schedule) else "publish"

    def build(saver):
        stage_action = None

        def prepare(_state):
            nonlocal stage_action
            stage_action, sibling = prepare_episode(service)
            service.graph_trace["nodes"].append("prepare")
            return {"cursor": 0, "sibling": service.capture(sibling)}

        def step(event):
            def node(state):
                service.graph_trace["nodes"].append(event)
                service.tick += 1
                service.record("scheduled", action=event)
                update = {"cursor": state["cursor"] + 1}
                if event == "stage":
                    update["old"] = service.capture(stage_action())
                else:
                    actions[event]()
                return update
            return node

        def resume_gate(state):
            if interrupt("candidate_checkpointed") != "continue":
                raise ValueError("Unexpected benchmark resume signal")
            service.graph_trace["nodes"].append("resume_gate")
            return {"cursor": state["cursor"]}

        def publish(state):
            service.graph_trace["nodes"].append("publish")
            old = service.restored(state.get("old"))
            sibling = service.restored(state.get("sibling"))
            service.tick += 1
            service.publish("target", old, plan.scenario, plan.shape, plan.replay)
            if plan.context == "none":
                service.tick += 1
                service.publish("sibling", sibling, plan.scenario + "/sibling", "independent", (C,))
            return {"cursor": state["cursor"]}

        graph = StateGraph(EpisodeState)
        graph.add_node("prepare", prepare)
        graph.add_node("resume_gate", resume_gate)
        graph.add_node("publish", publish)
        graph.add_edge(START, "prepare")
        graph.add_edge("publish", END)
        destinations = dict.fromkeys((*schedule, "publish"))
        for event in schedule:
            graph.add_node(event, step(event))
        graph.add_edge("stage", "resume_gate")
        routing = {name: name for name in destinations}
        for node in ("prepare", "resume_gate", *actions):
            graph.add_conditional_edges(node, route, routing)
        return graph.compile(checkpointer=saver)

    config = {"configurable": {"thread_id": run_id}}
    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = build(saver)
        stopped = graph.invoke({"cursor": 0}, config)
        snapshot = graph.get_state(config)
        if not stopped.get("__interrupt__") or snapshot.next != ("resume_gate",):
            raise ValueError("LangGraph did not pause at the staging checkpoint")
        checkpoint_id = snapshot.config["configurable"]["checkpoint_id"]
        checkpoint_hash = fingerprint(snapshot.values)
        state_bytes = len(json_text(snapshot.values).encode())

    with SqliteSaver.from_conn_string(str(database)) as saver:
        graph = build(saver)
        snapshot = graph.get_state(config)
        if (snapshot.next != ("resume_gate",) or checkpoint_hash != fingerprint(snapshot.values)
                or snapshot.config["configurable"]["checkpoint_id"] != checkpoint_id):
            raise ValueError("Persisted LangGraph checkpoint did not match the staged state")
        graph.invoke(Command(resume="continue"), config)
        if graph.get_state(config).next:
            raise ValueError("LangGraph did not reach completion after resume")
    service.graph_trace["checkpoint"] = {"id": checkpoint_id, "sha256": checkpoint_hash,
                                          "state_bytes": state_bytes, "database": database.name, "reopened": True}
    return service
