"""Reusable sheet operations for systems with percentile tracks."""

from storybooks.platform.ports import check, plain

TRACKS = {"hp": "生命", "san": "理智", "mp": "魔法", "luck": "幸运"}


def describe(system, policy):
    return dict(
        system=system,
        policy=policy,
        fields={"name": {"kind": "text", "maxLength": 24}},
        tracks=list(TRACKS),
        draws=[],
        actions=["act", "check"],
    )


def validate(draft, draws=(), constraints=None):
    check(
        set(draft)
        <= set(TRACKS)
        | {"max_" + k for k in TRACKS}
        | {"name", "attributes", "skills", "conditions"}
    )
    result = {"name": plain(draft["name"], 24)}
    for key in TRACKS:
        value = draft[key]
        cap = draft.get("max_" + key, 100)
        check(type(value) is int and type(cap) is int and 0 <= value <= cap <= 999)
        result.update({key: value, "max_" + key: cap})
    for key in ("skills", "attributes"):
        values = draft.get(key, {})
        check(
            all(
                plain(k, 40) and type(v) is int and 0 <= v <= 100
                for k, v in values.items()
            )
        )
        result[key] = dict(values)
    result["conditions"] = [plain(v, 40) for v in draft.get("conditions", ())]
    return result


def display(sheet):
    tracks = []
    for key, label in TRACKS.items():
        current, cap = sheet[key], sheet["max_" + key]
        track = dict(label=label, value=f"{current} / {cap}")
        if cap > 0 and 0 <= current <= cap:
            track.update(current=current, max=cap, ratio=current / cap)
        tracks.append(track)
    return dict(
        name=sheet["name"],
        tracks=tracks,
        conditions=sheet["conditions"],
        skills=sheet["skills"],
        attributes=sheet["attributes"],
        actions=["act", "check"],
    )


def apply(sheet, patch):
    check(set(patch) <= set(TRACKS) | {"add", "remove"})
    result = dict(sheet)
    changes = []
    for k in TRACKS:
        if k in patch:
            check(type(patch[k]) is int)
            result[k] += patch[k]
            changes.append(dict(label=TRACKS[k], delta=patch[k], value=result[k]))
    conditions = list(sheet["conditions"])
    for op in ("remove", "add"):
        check(isinstance(patch.get(op, []), (list, tuple)))
        for name in patch.get(op, ()):
            check((name in conditions) == (op == "remove"))
            (conditions.remove if op == "remove" else conditions.append)(name)
            changes.append(dict(label=name, condition=op))
    result["conditions"] = conditions
    return validate(result), changes


def threshold(request, sheet):
    key = request["skill"]
    options = {
        **sheet["attributes"],
        **sheet["skills"],
        **{k: sheet[k] for k in TRACKS},
    }
    check(key in options)
    return options[key]
