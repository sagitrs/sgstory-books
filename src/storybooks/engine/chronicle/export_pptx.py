"""Minimal DrawingML with native text boxes, a blank master and a related layout."""

from io import BytesIO
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile

from .presentation import colophon, details

O = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS = f'xmlns:p="{P}" xmlns:a="{A}" xmlns:r="{O}"'
TREE = '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>'


def relations(items):
    links = "".join(
        f'<Relationship Id="rId{i}" Type="{O}/{kind}" Target="{path}"/>'
        for i, (kind, path) in enumerate(items, 1)
    )
    return f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{links}</Relationships>'


def theme():
    colors = "".join(
        f'<a:{k}><a:srgbClr val="{v}"/></a:{k}>'
        for k, v in zip(
            "dk1 lt1 dk2 lt2 accent1 accent2 accent3 accent4 accent5 accent6 hlink folHlink".split(),
            "241B17 FFFFFF 534136 FAF6ED 456866 325673 887346 844335 743942 503657 274880 685380".split(),
        )
    )
    fonts = "".join(
        f'<a:{k}Font><a:latin typeface="Calibri"/><a:ea typeface="宋体"/><a:cs typeface="Arial"/></a:{k}Font>'
        for k in ("major", "minor")
    )
    fill = '<a:solidFill><a:schemeClr val="phClr"/></a:solidFill>'
    line = '<a:ln w="9525">' + fill + "</a:ln>"
    return f"""<a:theme xmlns:a="{A}" name="Paper"><a:themeElements>
    <a:clrScheme name="Paper">{colors}</a:clrScheme><a:fontScheme name="Text">{fonts}</a:fontScheme>
    <a:fmtScheme name="Basic"><a:fillStyleLst>{fill * 3}</a:fillStyleLst><a:lnStyleLst>{line * 3}</a:lnStyleLst>
    <a:effectStyleLst>{"<a:effectStyle><a:effectLst/></a:effectStyle>" * 3}</a:effectStyleLst>
    <a:bgFillStyleLst>{fill * 3}</a:bgFillStyleLst></a:fmtScheme></a:themeElements></a:theme>"""


def box(i, text, y, size, height):
    lines = "".join(
        f'<a:p><a:r><a:rPr lang="zh-CN" sz="{size}"/><a:t xml:space="preserve">{escape(line)}</a:t></a:r></a:p>'
        for line in text.split("\n")
    )
    return f"""<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="Text {i}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>
    <p:spPr><a:xfrm><a:off x="600000" y="{y}"/><a:ext cx="10900000" cy="{height}"/></a:xfrm>
    <a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/></p:spPr>
    <p:txBody><a:bodyPr wrap="square"><a:normAutofit/></a:bodyPr><a:lstStyle/>{lines}</p:txBody></p:sp>"""


def pages(book):
    yield "故事书", book["title"]
    for e in book["entries"]:
        yield e["id"] + " · " + e["speaker"], e["text"] + "\n" + details(e)
    yield "全书终", colophon(book)
    yield "署名与许可", book["credits"]


def render(book):
    buf = BytesIO()
    with ZipFile(buf, "w", ZIP_DEFLATED) as z:
        types = []

        def part(name, kind, xml, rels=()):
            mime = "theme" if kind == "theme" else "presentationml." + kind
            types.append(
                f'<Override PartName="/ppt/{name}" ContentType="application/vnd.openxmlformats-officedocument.{mime}+xml"/>'
            )
            z.writestr("ppt/" + name, xml)
            if rels:
                folder, _, leaf = name.rpartition("/")
                z.writestr(
                    "ppt/"
                    + (folder + "/" if folder else "")
                    + "_rels/"
                    + leaf
                    + ".rels",
                    relations(rels),
                )

        z.writestr(
            "_rels/.rels", relations([("officeDocument", "ppt/presentation.xml")])
        )
        part("theme/theme1.xml", "theme", theme())
        master = "slideMasters/slideMaster1.xml"
        layout = "slideLayouts/slideLayout1.xml"
        cs = f"<p:cSld><p:spTree>{TREE}</p:spTree></p:cSld>"
        part(
            master,
            "slideMaster",
            f"""<p:sldMaster {NS}>{cs}<p:clrMap bg1="lt1" tx1="dk1" bg2="lt2" tx2="dk2"
            accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6"
            hlink="hlink" folHlink="folHlink"/><p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst></p:sldMaster>""",
            [("slideLayout", "../" + layout), ("theme", "../theme/theme1.xml")],
        )
        part(
            layout,
            "slideLayout",
            f'<p:sldLayout {NS} type="blank">{cs}</p:sldLayout>',
            [("slideMaster", "../" + master)],
        )
        rels = [("slideMaster", master)]
        ids = []
        for title, text in pages(book):
            while text:
                end = min(320, len(text))
                if text[:end].count("\n") >= 10:
                    end = len("\n".join(text.split("\n")[:10])) + 1
                n = len(rels)
                shape = box(2, title, 350000, 2400, 800000) + box(
                    3, text[:end], 1250000, 1800, 5100000
                )
                text = text[end:]
                name = f"slides/slide{n}.xml"
                part(
                    name,
                    "slide",
                    f"<p:sld {NS}><p:cSld><p:spTree>{TREE}{shape}</p:spTree></p:cSld></p:sld>",
                    [("slideLayout", "../" + layout)],
                )
                ids.append(f'<p:sldId id="{255 + n}" r:id="rId{n + 1}"/>')
                rels.append(("slide", name))
        part(
            "presentation.xml",
            "presentation.main",
            f"""<p:presentation {NS}><p:sldMasterIdLst>
            <p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:sldIdLst>{"".join(ids)}</p:sldIdLst>
            <p:sldSz cx="12192000" cy="6858000"/><p:notesSz cx="6858000" cy="9144000"/></p:presentation>""",
            rels,
        )
        z.writestr(
            "[Content_Types].xml",
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            + "".join(types)
            + "</Types>",
        )
    return buf.getvalue()
