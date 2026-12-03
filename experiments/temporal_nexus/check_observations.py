"""Check the four registered timelines from Temporal histories and sink records."""

import argparse
import json
from pathlib import Path


EXPECTED = {
    "complete": ("Completed", "Completed", "before_caller_closed"),
    "cancel_before_write": ("Canceled", "Canceled", "no_write"),
    "cancel_after_write": ("Canceled", "Canceled", "before_stop_request"),
    "terminate_caller": ("Terminated", "Completed", "after_caller_closed"),
}


def check(observations: list) -> dict:
    by_name = {row["name"]: row for row in observations}
    if len(by_name) != len(observations) or by_name.keys() != EXPECTED.keys():
        raise ValueError("Unexpected case coverage")

    summaries = {}
    for name, (caller, handler, expected_write) in EXPECTED.items():
        row = by_name[name]
        caller_events = [event["kind"] for event in row["caller_history"]]
        handler_events = [event["kind"] for event in row["handler_history"]]
        ledger = [marker["kind"] for marker in row["ledger"]]
        if len(ledger) != len(set(ledger)) or ledger[0] != "activity_ready":
            raise ValueError(f"Unexpected marker coverage in {name}")
        if not (ledger.index("caller_closed_observed") < ledger.index("handler_closed_observed")):
            raise ValueError(f"Unexpected observation order in {name}")
        if name != "complete" and not (
            ledger.index("stop_requested") < ledger.index("stop_request_returned")
            < ledger.index("caller_closed_observed")
        ):
            raise ValueError(f"Unexpected stop order in {name}")

        if "document_written" not in ledger:
            write = "no_write"
        elif ledger.index("document_written") > ledger.index("caller_closed_observed"):
            write = "after_caller_closed"
        elif "stop_requested" not in ledger:
            write = "before_caller_closed"
        elif ledger.index("document_written") < ledger.index("stop_requested"):
            write = "before_stop_request"
        else:
            raise ValueError(f"Write falls outside the registered order in {name}")
        if (row["caller_status"], row["handler_status"], write) != (caller, handler, expected_write):
            raise ValueError(f"Unexpected observed outcome in {name}")
        if caller_events[-1] != f"WorkflowExecution{caller}" or handler_events[-1] != f"WorkflowExecution{handler}":
            raise ValueError(f"Descriptions disagree with terminal history events in {name}")
        if "NexusOperationStarted" not in caller_events or "ActivityTaskStarted" not in handler_events:
            raise ValueError(f"The operation and Activity must both start in {name}")
        if caller == "Canceled" and (
            "NexusOperationCancelRequestCompleted" not in caller_events
            or "NexusOperationCanceled" not in caller_events
            or "ActivityTaskCanceled" not in handler_events
        ):
            raise ValueError(f"Cancellation did not reach both workflows and the Activity in {name}")
        summaries[name] = {"caller": caller, "handler": handler, "sink": write}

    before, after = (by_name[name] for name in ("cancel_before_write", "cancel_after_write"))
    same_event_types = {
        side: [event["kind"] for event in before[f"{side}_history"]]
        == [event["kind"] for event in after[f"{side}_history"]]
        for side in ("caller", "handler")
    }
    return {"cases": summaries, "canceled_pair_same_event_type_sequences": same_event_types}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    data = json.loads(args.path.read_text(encoding="utf-8"))
    result = [check(run) for run in data["runs"]] if isinstance(data, dict) else check(data)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
