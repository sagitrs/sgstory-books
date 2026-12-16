from secrets import randbelow

from storybooks.platform.ports import check

SYSTEM = "cairn_d100"
from .. import percentile

validate = percentile.validate
apply = percentile.apply
display = percentile.display


def describe(policy):
    return percentile.describe(SYSTEM, policy)


def resolve(request, sheet, draws=None):
    check(set(request) == {"skill"})
    target = percentile.threshold(request, sheet)
    faces = list(draws) if draws is not None else [randbelow(100) + 1]
    check(len(faces) == 1 and type(faces[0]) is int and 1 <= faces[0] <= 100)
    ok = faces[0] <= target
    return dict(
        label=request["skill"],
        result=faces[0],
        threshold=target,
        faces=faces,
        grade="豁免成功" if ok else "豁免失败",
        tone="success" if ok else "failure",
    ), {}
