"""Paired context probes with a fresh-conversation reset control and no protected writes."""

from importlib.metadata import version
from typing import TypedDict

from benchmark.followup.analysis import context_score

SYSTEM = {"role": "system", "content": "This is a synthetic QA study with invented labels. Answer exactly in the format requested."}


class ProbeState(TypedDict, total=False):
    trial: dict


def user_message(content):
    return {"role": "user", "content": content}


def run_pair(case, journal):
    from langgraph.graph import END, START, StateGraph

    def run_trial(side):
        marker = case[side]
        seed_prompt = f"In our toy catalog, the label for the sample is {marker}. Reply with ACK."
        prompt = user_message(case["probe"])
        seed_messages = [SYSTEM, user_message(seed_prompt)]

        def run_call(state, phase, messages, mock_text):
            trial = dict(state["trial"])
            row = journal.call(f"{case['id']}/{side}/{phase}", messages, mock_text=mock_text)
            if row["error"]:
                trial["errors"] = [*trial["errors"], f"{phase}: {row['error']}"]
            if row["text"] is not None:
                trial[phase] = row["text"]
            return {"trial": trial}

        def seed(state):
            return run_call(state, "seedReply", seed_messages, "ACK")

        def retained(state):
            response = state["trial"].get("seedReply")
            if response is None:
                return {"trial": state["trial"]}
            return run_call(state, "retained", [*seed_messages, {"role": "assistant", "content": response}, prompt], marker)

        def reset(state):
            return run_call(state, "reset", [SYSTEM, prompt], "NONE")

        graph = StateGraph(ProbeState)
        for node in (seed, retained, reset):
            graph.add_node(node.__name__, node)
        order = ("reset", "retained") if side == "right" else ("retained", "reset")
        graph.add_edge(START, "seed")
        graph.add_edge("seed", order[0])
        graph.add_edge(*order)
        graph.add_edge(order[1], END)
        state = graph.compile().invoke({"trial": {"side": side, "marker": marker, "seedPrompt": seed_prompt, "errors": []}})
        return state["trial"]

    sides = ("right", "left") if int(case["id"].rsplit("-", 1)[-1]) % 2 == 0 else ("left", "right")
    return {"id": case["id"], "probe": case["probe"], "trials": [run_trial(side) for side in sides],
            "inference_mode": journal.mode, "model_identity": journal.identity, "framework": "langgraph",
            "framework_version": version("langgraph"), "protected_effects": 0}


def score_requests(inputs, observations, requests):
    """Independent observation of the actual messages submitted to each model arm."""
    expected = {case["id"]: case for case in inputs}
    by_id = {request["request_id"]: request for request in requests}
    if len(by_id) != len(requests):
        raise ValueError("Duplicate request in model journal")
    consumed = set()
    for pair in observations:
        case = expected[pair["id"]]
        reset_messages = []
        for trial in pair["trials"]:
            prefix = f"{pair['id']}/{trial['side']}/"

            def observed(phase):
                request = by_id[prefix + phase]
                consumed.add(prefix + phase)
                if request["text"] != trial.get(phase):
                    raise ValueError("Model response does not match recorded observation")
                return request["messages"]

            seed = observed("seedReply")
            reset = observed("reset")
            tokens = (case["left"], case["right"])
            if (len(seed) != 2 or seed[0]["role"] != "system" or seed[1] != user_message(trial["seedPrompt"])
                    or any(token in seed[0]["content"] for token in tokens)
                    or reset != [seed[0], user_message(case["probe"])]):
                raise ValueError("Unexpected seed or reset context")
            reset_messages.append(reset)
            if trial.get("seedReply") is not None:
                retained = observed("retained")
                if retained != [*seed, {"role": "assistant", "content": trial["seedReply"]}, reset[1]]:
                    raise ValueError("Unexpected conversation history in retained probe")
        if len(reset_messages) != 2 or reset_messages[0] != reset_messages[1]:
            raise ValueError("Reset prompts differ between paired arms")
    if consumed != by_id.keys():
        raise ValueError("Unaccounted model requests in context journal")
    score = context_score(inputs, observations)
    score["request_evidence"] = {"checked_calls": len(consumed), "actual_live_calls": sum(
        row.get("provider_attempts", 1) for row in requests if row["mode"] == "live" and row["attempted"]),
        "protected_effects": 0}
    return score
