from ...platform.ports import dump


def render(book):
    return dump(book).encode("utf8")
