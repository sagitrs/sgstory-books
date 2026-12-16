from secrets import randbelow

from storybooks.platform.ports import check

SYSTEM = "coc7_d100"
from .. import percentile

validate = percentile.validate
apply = percentile.apply
display = percentile.display


def describe(policy):
    return percentile.describe(SYSTEM, policy)


def grade(value, target):
    if value == 1:
        return "critical"
    if value == 100 or (target < 50 and value >= 96):
        return "fumble"
    if value <= target // 5:
        return "extreme"
    if value <= target // 2:
        return "hard"
    return "regular" if value <= target else "failure"


def resolve(request, sheet, draws=None):
    check(set(request) <= {"skill", "bonus", "penalty", "difficulty"})
    target = percentile.threshold(request, sheet)
    bonus, penalty = request.get("bonus", 0), request.get("penalty", 0)
    check(all(type(n) is int and 0 <= n <= 2 for n in (bonus, penalty)))
    count = 2 + abs(bonus - penalty)
    faces = list(draws) if draws is not None else [randbelow(10) for _ in range(count)]
    check(len(faces) == count and all(type(n) is int and 0 <= n < 10 for n in faces))
    alternatives = [(10 * t + faces[0]) or 100 for t in faces[1:]]
    value = (min if bonus > penalty else max)(alternatives)
    rank = grade(value, target)
    grades = ["critical", "extreme", "hard", "regular", "failure", "fumble"]
    difficulty = request.get("difficulty", "regular")
    check(difficulty in grades[:4])
    return dict(
        label=request["skill"],
        result=value,
        threshold=target,
        hard=target // 2,
        extreme=target // 5,
        grade=rank,
        tone="success" if grades.index(rank) <= grades.index(difficulty) else "failure",
        faces=faces,
        alternatives=alternatives,
        difficulty=difficulty,
    ), {}
