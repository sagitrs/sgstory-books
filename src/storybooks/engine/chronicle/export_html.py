from html import escape

from .presentation import colophon, details


def render(book):
    pages = []
    for e in book["entries"]:
        pages.append(
            f'<article id="{e["id"]}"><small>{e["id"]}</small><h2>{escape(e["speaker"])}</h2>'
            f"<p>{escape(e['text'])}</p><small>{escape(details(e))}</small></article>"
        )
    title = escape(book["title"])
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width"><title>{title}</title>
    <style>body{{margin:auto;max-width:40em;padding:2em;background:#faf6ed;color:#251c18;line-height:1.7}}
    article,footer{{white-space:pre-wrap;overflow-wrap:anywhere;break-before:page;padding:2em 0;border-top:1px solid #a69076}}
    #mode:checked~main article{{min-height:95vh}} #large:checked~main{{font-size:1.35em}}
    label{{margin-right:1em}} small{{color:#614d39}}</style></head><body>
    <h1>{title}</h1><input id="mode" type="checkbox"><label for="mode">分页</label>
    <input id="large" type="checkbox"><label for="large">大字</label>
    <main><h2>第一章</h2>{"".join(pages)}<footer><h2>全书终</h2>{escape(colophon(book))}
    <h2>署名与许可</h2>{escape(book["credits"])}</footer></main></body></html>""".encode()
