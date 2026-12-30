#!/usr/bin/env python3
"""표준 라이브러리만으로 xlsx를 쓰고 읽는다 (openpyxl이 없는 환경 대비).

- 쓰기: 시트 여러 장, 숫자는 숫자 칸·나머지는 글자 칸. 압축 안 시각을 고정해 같은 입력이면 같은 파일(sha256 동일).
  시트마다 선택 사항(opts): 열 너비 `widths`, 머리줄 고정 끄기 `freeze=False`, 꺾은선 차트 `charts`(아래 _chart_xml).
  빈 칸은 칸을 쓰지 않는다 — 차트에서도 0이 아니라 끊긴 점(gap)으로 그린다.
- 읽기: 첫 시트(또는 이름으로 고른 시트)의 칸 값을 글자로 돌려준다(키워드 목록 입력용).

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


def _cell(ref, v, bold=False):
    # 서식(styles.xml): 1 = 정수 #,##0 · 2 = 굵은 글자 — 값은 그대로, 보이는 모양만. 소수(비율·평균)는 일반 서식 그대로
    if v is None or v == "":
        return ""
    if isinstance(v, bool):
        v = str(v)
    if isinstance(v, (int, float)):
        if isinstance(v, int):
            return f'<c r="{ref}" s="1"><v>{v}</v></c>'
        return f'<c r="{ref}"><v>{v}</v></c>'
    t = escape(str(v)).replace("\n", "&#10;")
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", t)
    sb = ' s="2"' if bold else ""
    return f'<c r="{ref}"{sb} t="inlineStr"><is><t xml:space="preserve">{t}</t></is></c>'


def _sheet_xml(rows, opts=None, drawing_rid=None):
    opts = opts or {}
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">']
    if opts.get("freeze", True):
        out.append('<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>')
    else:
        out.append('<sheetViews><sheetView workbookViewId="0"/></sheetViews>')
    if opts.get("widths"):
        out.append("<cols>" + "".join(f'<col min="{i}" max="{i}" width="{w}" customWidth="1"/>'
                                       for i, w in enumerate(opts["widths"], 1) if w) + "</cols>")
    out.append("<sheetData>")
    bold = set(opts.get("bold_rows") or ())
    if opts.get("freeze", True):
        bold.add(1)   # 머리줄
    for r, row in enumerate(rows, 1):
        cells = "".join(_cell(f"{_col(c)}{r}", v, r in bold) for c, v in enumerate(row))
        out.append(f'<row r="{r}">{cells}</row>')
    out.append("</sheetData>")
    if drawing_rid:
        out.append(f'<drawing r:id="{drawing_rid}"/>')
    out.append("</worksheet>")
    return "".join(out)


def _ref(sheet, c1, r1, c2, r2):
    q = "'" + str(sheet).replace("'", "''") + "'"
    return f"{q}!${_col(c1)}${r1}:${_col(c2)}${r2}"


def _chart_xml(ch, sheet):
    """꺾은선 차트 하나. ch = {"title", "cats": (열, 시작 행, 끝 행), "series": [((이름 열, 이름 행), 값 열)], "sheet"(생략 시 같은 시트)}
    열은 0부터, 행은 1부터. 빈 칸은 dispBlanksAs=gap — 결측을 0으로 그리지 않는다."""
    src = ch.get("sheet") or sheet
    cc, r1, r2 = ch["cats"]
    cache = ch.get("cache") or {}   # 계산하지 않는 뷰어도 그리게 값 사본을 같이 넣는다 · 빈 값은 점을 넣지 않는다(gap)

    def strc(vals):
        return (f'<c:strCache><c:ptCount val="{len(vals)}"/>'
                + "".join(f'<c:pt idx="{k}"><c:v>{escape(str(v))}</c:v></c:pt>' for k, v in enumerate(vals)) + "</c:strCache>")

    def numc(vals):
        return (f'<c:numCache><c:formatCode>General</c:formatCode><c:ptCount val="{len(vals)}"/>'
                + "".join(f'<c:pt idx="{k}"><c:v>{v}</c:v></c:pt>' for k, v in enumerate(vals) if v not in ("", None))
                + "</c:numCache>")
    cats = cache.get("cats")
    ser = []
    for i, ((nc, nr), vc) in enumerate(ch["series"]):
        nm, vals = (cache.get("series") or [(None, None)] * (i + 1))[i]
        ser.append(
            f'<c:ser><c:idx val="{i}"/><c:order val="{i}"/>'
            f'<c:tx><c:strRef><c:f>{escape(_ref(src, nc, nr, nc, nr))}</c:f>{strc([nm]) if nm is not None else ""}</c:strRef></c:tx>'
            '<c:marker><c:symbol val="circle"/><c:size val="4"/></c:marker>'
            f'<c:cat><c:strRef><c:f>{escape(_ref(src, cc, r1, cc, r2))}</c:f>{strc(cats) if cats else ""}</c:strRef></c:cat>'
            f'<c:val><c:numRef><c:f>{escape(_ref(src, vc, r1, vc, r2))}</c:f>{numc(vals) if vals is not None else ""}</c:numRef></c:val>'
            '<c:smooth val="0"/></c:ser>')
    title = escape(str(ch.get("title", "")))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<c:chart>'
            f'<c:title><c:tx><c:rich><a:bodyPr/><a:p><a:r><a:t>{title}</a:t></a:r></a:p></c:rich></c:tx><c:overlay val="0"/></c:title>'
            '<c:autoTitleDeleted val="0"/><c:plotArea><c:layout/>'
            '<c:lineChart><c:grouping val="standard"/><c:varyColors val="0"/>' + "".join(ser) +
            '<c:marker val="1"/><c:axId val="10"/><c:axId val="20"/></c:lineChart>'
            '<c:catAx><c:axId val="10"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
            '<c:axPos val="b"/><c:tickLblPos val="nextTo"/><c:crossAx val="20"/><c:crosses val="autoZero"/>'
            '<c:auto val="1"/><c:lblAlgn val="ctr"/><c:lblOffset val="100"/></c:catAx>'
            '<c:valAx><c:axId val="20"/><c:scaling><c:orientation val="minMax"/></c:scaling><c:delete val="0"/>'
            '<c:axPos val="l"/><c:majorGridlines/><c:numFmt formatCode="#,##0" sourceLinked="0"/>'
            '<c:tickLblPos val="nextTo"/><c:crossAx val="10"/><c:crosses val="autoZero"/></c:valAx>'
            '</c:plotArea><c:legend><c:legendPos val="b"/><c:overlay val="0"/></c:legend>'
            '<c:plotVisOnly val="1"/><c:dispBlanksAs val="gap"/></c:chart></c:chartSpace>')


def _drawing_xml(anchors):
    parts = []
    for i, (c1, r1, c2, r2) in enumerate(anchors, 1):
        parts.append(
            f'<xdr:twoCellAnchor><xdr:from><xdr:col>{c1}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r1}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:from>'
            f'<xdr:to><xdr:col>{c2}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r2}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to>'
            f'<xdr:graphicFrame macro=""><xdr:nvGraphicFramePr><xdr:cNvPr id="{i + 1}" name="차트 {i}"/><xdr:cNvGraphicFramePr/></xdr:nvGraphicFramePr>'
            '<xdr:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/></xdr:xfrm>'
            '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            f'<c:chart xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" r:id="rId{i}"/>'
            '</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData/></xdr:twoCellAnchor>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">' + "".join(parts) + "</xdr:wsDr>")


_REL = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">')


def _safe_name(name, used):
    n = re.sub(r"[\[\]:*?/\\]", "_", str(name))[:31] or "Sheet"
    base, k = n, 2
    while n in used:
        n = f"{base[:28]}_{k}"; k += 1
    used.add(n)
    return n


def write_xlsx(path, sheets):
    """sheets: [(시트 이름, [[칸, …], …]) 또는 (시트 이름, 행들, opts), …]
    opts: {"widths": [열 너비…], "freeze": bool, "charts": [{"title", "cats", "series", "anchor": (열1, 행1, 열2, 행2)}]}"""
    sheets = [(t[0], t[1], t[2] if len(t) > 2 else {}) for t in sheets]
    used = set()
    names = [_safe_name(n, used) for n, _, _ in sheets]
    chart_no, drawing_no, extra_types = 0, 0, []
    sheet_files = {}
    for i, (_, rows, opts) in enumerate(sheets, 1):
        charts = opts.get("charts") or []
        rid = None
        if charts:
            drawing_no += 1
            rid = "rId1"
            rels = []
            for k, ch in enumerate(charts, 1):
                chart_no += 1
                sheet_files[f"xl/charts/chart{chart_no}.xml"] = _chart_xml(ch, names[i - 1])
                extra_types.append(f'<Override PartName="/xl/charts/chart{chart_no}.xml" '
                                   'ContentType="application/vnd.openxmlformats-officedocument.drawingml.chart+xml"/>')
                rels.append(f'<Relationship Id="rId{k}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/chart" '
                            f'Target="../charts/chart{chart_no}.xml"/>')
            sheet_files[f"xl/drawings/drawing{drawing_no}.xml"] = _drawing_xml([ch["anchor"] for ch in charts])
            sheet_files[f"xl/drawings/_rels/drawing{drawing_no}.xml.rels"] = _REL + "".join(rels) + "</Relationships>"
            sheet_files[f"xl/worksheets/_rels/sheet{i}.xml.rels"] = (
                _REL + '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/drawing" '
                f'Target="../drawings/drawing{drawing_no}.xml"/></Relationships>')
            extra_types.append(f'<Override PartName="/xl/drawings/drawing{drawing_no}.xml" '
                               'ContentType="application/vnd.openxmlformats-officedocument.drawing+xml"/>')
        sheet_files[f"xl/worksheets/sheet{i}.xml"] = _sheet_xml(rows, opts, rid)
    files = {
        "[Content_Types].xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
                      'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                      for i in range(1, len(sheets) + 1))
            + "".join(extra_types) + "</Types>",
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
            + f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            + "</Relationships>",
        "xl/styles.xml":
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
            '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            '</styleSheet>',
    }
    files.update(sheet_files)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in files.items():
            info = zipfile.ZipInfo(name, date_time=_FIXED)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, body.encode("utf-8"))


def read_xlsx(path, sheet=None):
    """첫 시트(또는 이름이 sheet 인 시트)를 [[글자, …], …]로 읽는다. 빈 칸은 ''."""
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
        if sheet is not None:   # 시트 이름 → 순서 (이 모듈이 쓴 파일은 sheetN 이 N번째 시트다)
            names = re.findall(r'<sheet name="([^"]+)"', z.read("xl/workbook.xml").decode("utf-8"))
            if sheet not in names:
                raise KeyError(f"시트 없음: {sheet} (있는 시트: {', '.join(names)})")
            first = f"xl/worksheets/sheet{names.index(sheet) + 1}.xml"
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
