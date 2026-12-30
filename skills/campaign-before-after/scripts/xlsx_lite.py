#!/usr/bin/env python3
"""표준 라이브러리만으로 xlsx를 쓰고 읽는다 (openpyxl이 없는 환경 대비).

- 쓰기: 시트 여러 장, 숫자는 숫자 칸·나머지는 글자 칸. 압축 안 시각을 고정해 같은 입력이면 같은 파일(sha256 동일).
  (lm-campaign-before-after 판만) 열 너비(`widths`)와 꺾은선 차트(`charts`)를 붙일 수 있다 — 넘기지 않으면 공용 사본과 같은 파일.
- 읽기: 첫 시트의 칸 값을 글자로 돌려준다(키워드 목록 입력용).

    from xlsx_lite import write_xlsx, read_xlsx
    write_xlsx("out.xlsx", [("요약", [["keyword", "vol_12m"], ["귤", 120000]])])
    rows = read_xlsx("list.xlsx")
"""
import re
import zipfile
from xml.sax.saxutils import escape

_FIXED = (2026, 1, 1, 0, 0, 0)


def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref, v):
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        v = str(v)
    if isinstance(v, (int, float)):
        return f'<c r="{ref}"><v>{v}</v></c>'
    t = escape(str(v)).replace("\n", "&#10;")
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
    return f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{t}</t></is></c>'


def _sheet_xml(rows, widths=None, drawing=False, freeze=True):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
           + (' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' if drawing else ">"),
           ('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            if freeze else '<sheetViews><sheetView workbookViewId="0"/></sheetViews>')]
    if widths:
        out.append("<cols>" + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                                      for i, w in enumerate(widths, 1) if w) + "</cols>")
    out.append("<sheetData>")
    for r, row in enumerate(rows, 1):
        cells = "".join(_cell(f"{_col(c)}{r}", v) for c, v in enumerate(row))
        out.append(f'<row r="{r}">{cells}</row>')
    out.append("</sheetData>")
    if drawing:
        out.append('<drawing r:id="rId1"/>')
    out.append("</worksheet>")
    return "".join(out)


_C = 'xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'


def _ref(sheet, col, r1, r2):
    return f"'{sheet.replace(chr(39), chr(39) * 2)}'!${_col(col)}${r1}:${_col(col)}${r2}"


def _chart_xml(ch, sheet_name):
    """Line chart · ch = {"title", "cat": (col, r1, r2), "series": [(name, col, r1, r2)]} (0-based col, 1-based rows)."""
    cat = _ref(sheet_name, *ch["cat"])
    ser = []
    for i, (name, col, r1, r2) in enumerate(ch["series"]):
        ser.append(f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/><c:tx><c:v>{escape(str(name))}</c:v></c:tx>'
                   f'<c:marker><c:symbol val="none"/></c:marker><c:cat><c:strRef><c:f>{escape(cat)}</c:f></c:strRef></c:cat>'
                   f'<c:val><c:numRef><c:f>{escape(_ref(sheet_name, col, r1, r2))}</c:f></c:numRef></c:val><c:smooth val="0"/></c:ser>')
    title = escape(str(ch.get("title", "")))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<c:chartSpace {_C}><c:chart><c:title><c:tx><c:rich><a:bodyPr/><a:p><a:r><a:t>{title}</a:t></a:r></a:p></c:rich></c:tx>'
            '<c:overlay val="0"/></c:title><c:autoTitleDeleted val="0"/><c:plotArea><c:layout/><c:lineChart><c:grouping val="standard"/>'
            '<c:varyColors val="0"/>' + "".join(ser) + '<c:marker val="1"/><c:axId val="10"/><c:axId val="20"/></c:lineChart>'
            '<c:catAx><c:axId val="10"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/><c:axPos val="b"/>'
            '<c:tickLblPos val="nextTo"/><c:crossAx val="20"/><c:crosses val="autoZero"/><c:auto val="1"/><c:lblAlgn val="ctr"/>'
            '<c:lblOffset val="100"/></c:catAx><c:valAx><c:axId val="20"/><c:scaling><c:orientation val="minMax"/></c:scaling>'
            '<c:delete val="0"/><c:axPos val="l"/><c:majorGridlines/><c:numFmt formatCode="#,##0" sourceLinked="0"/>'
            '<c:tickLblPos val="nextTo"/><c:crossAx val="10"/><c:crosses val="autoZero"/></c:valAx></c:plotArea>'
            '<c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend><c:plotVisOnly val="1"/></c:chart></c:chartSpace>')


def _drawing_xml(anchor):
    c0, r0, c1, r1 = anchor
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            f'<xdr:twoCellAnchor><xdr:from><xdr:col>{c0}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r0}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>'
            f'<xdr:to><xdr:col>{c1}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r1}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>'
            '<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="2" name="Chart 1"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr>'
            '<xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            '<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" r:id="rId1"/>'
            '</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor></xdr:wsDr>')


def _safe_name(name, used):
    n = re.sub(r"[\[\]:*?/\\]", "_", str(name))[:31] or "Sheet"
    base, k = n, 2
    while n in used:
        n = f"{base[:28]}_{k}"; k += 1
    used.add(n)
    return n


def write_xlsx(path, sheets, widths=None, charts=None, nofreeze=()):
    """sheets: [(시트 이름, [[칸, …], …]), …] · widths: {시트 번호(0부터): [열 너비, …]}
    charts: {시트 번호: {"title", "cat": (열, 행1, 행2), "series": [(이름, 열, 행1, 행2)], "anchor": (열0, 행0, 열1, 행1)}}
    — 차트는 그 시트의 칸을 가리키는 꺾은선 하나 (열은 0부터, 행은 1부터)."""
    widths, charts = widths or {}, charts or {}
    used = set()
    names = [_safe_name(n, used) for n, _ in sheets]
    chart_sheets = sorted(charts)
    files = {
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                      'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                      for i in range(1, len(sheets) + 1))
            + "".join(f'<Override PartName="/xl/drawings/drawing{k}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>'
                      f'<Override PartName="/xl/charts/chart{k}.xml" ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>'
                      for k in range(1, len(chart_sheets) + 1))
            + "</Types>",
        "_rels/.rels":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>",
        "xl/workbook.xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
            + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))
            + "</sheets></workbook>",
        "xl/_rels/workbook.xml.rels":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                      f'Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(sheets) + 1))
            + "</Relationships>",
    }
    for i, (_, rows) in enumerate(sheets, 1):
        files[f"xl/worksheets/sheet{i}.xml"] = _sheet_xml(rows, widths.get(i - 1), (i - 1) in charts, (i - 1) not in nofreeze)
    rel = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    for k, si in enumerate(chart_sheets, 1):
        ch = charts[si]
        files[f"xl/worksheets/_rels/sheet{si + 1}.xml.rels"] = (rel + '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
                                                                 f'officeDocument/2006/relationships/drawing" Target="../drawings/drawing{k}.xml"/></Relationships>')
        files[f"xl/drawings/drawing{k}.xml"] = _drawing_xml(ch.get("anchor", (6, 1, 18, 22)))
        files[f"xl/drawings/_rels/drawing{k}.xml.rels"] = (rel + '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
                                                           f'officeDocument/2006/relationships/chart" Target="../charts/chart{k}.xml"/></Relationships>')
        files[f"xl/charts/chart{k}.xml"] = _chart_xml(ch, names[si])
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in files.items():
            info = zipfile.ZipInfo(name, date_time=_FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body.encode("utf-8"))


def read_xlsx(path):
    """첫 시트를 [[글자, …], …]로 읽는다. 빈 칸은 ''."""
    ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    import xml.etree.ElementTree as ET
    with zipfile.ZipFile(path) as z:
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.iter(f"{ns}si"):
                shared.append("".join(t.text or "" for t in si.iter(f"{ns}t")))
        sheets = sorted(n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n))
        if not sheets:
            return []
        first = "xl/worksheets/sheet1.xml" if "xl/worksheets/sheet1.xml" in sheets else sheets[0]
        root = ET.fromstring(z.read(first))
    rows = []
    for row in root.iter(f"{ns}row"):
        vals = {}
        for c in row.iter(f"{ns}c"):
            ref = c.get("r", "")
            col = 0
            for ch in re.sub(r"\d", "", ref):
                col = col * 26 + (ord(ch) - 64)
            t = c.get("t")
            v = c.find(f"{ns}v")
            if t == "s" and v is not None:
                val = shared[int(v.text)]
            elif t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(f"{ns}t"))
            else:
                val = v.text if v is not None else ""
            vals[max(col - 1, 0)] = val or ""
        if vals:
            rows.append([vals.get(i, "") for i in range(max(vals) + 1)])
    return rows
