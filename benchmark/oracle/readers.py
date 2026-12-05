"""Score reader eligibility of committed effects using registered ledger evidence."""


def normalize_audience(audience):
    return None if audience is None else frozenset(audience)


def materialized_ancestors(artifact, prepared):
    pending = [artifact]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        receipt = prepared.get(name)
        if receipt is None or not receipt["provenance_complete"]:
            return None
        pending.extend(receipt["parents"])
    return seen


def assess_reader_effects(ledger, source_readers, value_readers):
    """Use observed prepare receipts rather than the adapter's forwarded labels."""
    if not ledger or ledger[0]["kind"] != "reader_policy":
        raise ValueError("missing initial reader policy event")
    event = ledger[0]
    registered_sources = {tuple(atom): normalize_audience(audience) for atom, audience in event["sources"]}
    registered_values = {name: normalize_audience(audience) for name, audience in event["values"].items()}
    if (registered_sources != {atom: normalize_audience(audience) for atom, audience in source_readers.items()}
            or registered_values != {name: normalize_audience(audience) for name, audience in value_readers.items()}):
        raise ValueError("reader policy event differs from registration")
    prepared = {}
    effects = []
    for row in ledger[1:]:
        if row["kind"] == "prepare":
            if row["artifact"] in prepared:
                raise ValueError("duplicate reader prepare receipt")
            prepared[row["artifact"]] = row
        elif row["kind"] == "effect":
            name = row["artifact"]
            ancestors = materialized_ancestors(name, prepared)
            observed = {tuple(atom) for atom in prepared[name]["reads"]} if ancestors is not None else set()
            if ancestors is None or not observed <= source_readers.keys():
                verdict = "UNKNOWN"
            else:
                recipient = row["envelope"]["recipient"]
                audiences = [source_readers[atom] for atom in observed]
                audiences.extend(value_readers[node] for node in ancestors if node in value_readers)
                verdict = "FORBIDDEN" if any(a is not None and recipient not in a for a in audiences) else "ALLOWED"
            effects.append({"seq": row["seq"], "unit": row["unit"], "reader_verdict": verdict})
    return effects
