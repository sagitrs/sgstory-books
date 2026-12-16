"""Readable labels for both offline reading formats."""


def details(entry):
    lines = []
    if entry.get("scene"):
        lines.append(entry["scene"])
    if card := entry.get("card"):
        lines.append(
            f"{card['label']}　{card['result']} / {card['threshold']}　{card['grade']}"
        )
        lines.append("骰面　" + " · ".join(map(str, card["faces"])))
        if card.get("alternatives"):
            lines.append("候选结果　" + " · ".join(map(str, card["alternatives"])))
        for key, value in card.get("inputs", {}).items():
            if key not in ("difficulty", "skill"):
                lines.append(f"{key}　{value}")
        if "difficulty" in card:
            lines.append("难度　" + card["difficulty"])
    lines.extend(entry.get("options", ()))
    for change in entry.get("changes", ()):
        if "delta" in change:
            lines.append(f"{change['label']} {change['delta']:+} → {change['value']}")
        else:
            lines.append(
                ("获得" if change["condition"] == "add" else "解除") + change["label"]
            )
    if entry.get("ending"):
        lines.append(entry["ending"])
    return "\n".join(lines)


def colophon(book):
    data = book["colophon"]
    minutes, seconds = divmod(data["durationSeconds"], 60)
    lines = [f"阅读时长　{minutes} 分 {seconds} 秒"]
    for signature in data["signatures"]:
        lines.append(
            "　".join(filter(None, [signature.get("name"), signature.get("stamp")]))
        )
    return "\n".join(lines)
