from storybooks.platform.ports import check, plain


def describe(policy):
    return dict(
        system="narrative_freeform",
        policy=policy,
        fields={"name": {"kind": "text", "maxLength": 24}},
        draws=[],
        tracks=[],
        actions=["act"],
    )


def validate(draft, draws=(), constraints=None):
    check(set(draft) == {"name"})
    return {"name": plain(draft["name"], 24)}


def apply(sheet, patch):
    check(not patch)
    return sheet, []


def display(sheet):
    return dict(name=sheet["name"], tracks=[], conditions=[], actions=["act"])


def resolve(check, sheet, draws=None):
    from storybooks.platform.ports import Error

    raise Error(422, "no_rolls")
