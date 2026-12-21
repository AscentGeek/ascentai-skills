#!/usr/bin/env python3
"""xlsx_lite.py · 표준 라이브러리(zipfile)만으로 .xlsx 를 쓴다.

openpyxl 을 설치할 수 없는 환경에서도 돌게 하려는 것이다. 지원하는 것은 이 스킬에 필요한 만큼:
  - 시트 여러 개 · 문자열(inline) · 숫자 · 빈칸
  - 머리글 굵게 · 첫 행 고정 · 열 너비 · 자동 필터
  - 숫자 서식 세 가지: 정수(#,##0) · 소수 한 자리(#,##0.0) · 퍼센트(0.00%)

사용:
    wb = Workbook()
    ws = wb.sheet("요약표", widths=[20, 10])
    ws.row(["키워드", "값"], header=True)
    ws.row(["립밤", Num(1234)])
    ws.row(["증감률", Pct(0.125)])
    wb.save("out.xlsx")
"""
import re
import zipfile
from xml.sax.saxutils import escape

_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")

# cellXfs 순서 = 스타일 번호
S_TEXT, S_HEAD, S_INT, S_DEC, S_PCT, S_WRAP = 0, 1, 2, 3, 4, 5


class Num:
    def __init__(self, v, decimals=0):
        self.v, self.style = v, (S_INT if decimals == 0 else S_DEC)


class Pct:
    def __init__(self, v):
        self.v, self.style = v, S_PCT


def _col(i):
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


class Sheet:
    def __init__(self, name, widths=None):
        if len(name) > 31 or re.search(r"[\[\]\*\?/\\:]", name):
            raise ValueError(f"시트 이름으로 쓸 수 없음: {name!r}")
        self.name, self.widths, self.rows = name, widths or [], []
        self.filter_rows = None

    def set_filter(self):
        """지금까지 쓴 행(머리글 포함)에 자동 필터를 건다."""
        self.filter_rows = len(self.rows)

    def row(self, cells, header=False):
        self.rows.append((cells, header))

    def xml(self):
        out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
               '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
               '<sheetViews><sheetView workbookViewId="0">'
               '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
               '</sheetView></sheetViews>']
        if self.widths:
            out.append("<cols>" + "".join(
                f'<col min="{i + 1}" max="{i + 1}" width="{w}" customWidth="1"/>'
                for i, w in enumerate(self.widths)) + "</cols>")
        out.append("<sheetData>")
        for r, (cells, header) in enumerate(self.rows, start=1):
            cs = []
            for c, v in enumerate(cells):
                ref = f"{_col(c)}{r}"
                if v is None or v == "":
                    continue
                if isinstance(v, (Num, Pct)):
                    if v.v is None:
                        continue
                    cs.append(f'<c r="{ref}" s="{v.style}"><v>{v.v}</v></c>')
                elif isinstance(v, bool):
                    cs.append(f'<c r="{ref}" t="inlineStr"><is><t>{"TRUE" if v else "FALSE"}</t></is></c>')
                elif isinstance(v, (int, float)):
                    cs.append(f'<c r="{ref}" s="{S_HEAD if header else S_TEXT}"><v>{v}</v></c>')
                else:
                    t = escape(_BAD.sub("", str(v)))
                    st = S_HEAD if header else (S_WRAP if "\n" in t else S_TEXT)
                    cs.append(f'<c r="{ref}" s="{st}" t="inlineStr"><is><t xml:space="preserve">{t}</t></is></c>')
            out.append(f'<row r="{r}">' + "".join(cs) + "</row>")
        out.append("</sheetData>")
        if self.filter_rows and self.filter_rows > 1 and self.rows:
            ncol = max(len(c) for c, _ in self.rows[:self.filter_rows])
            out.append(f'<autoFilter ref="A1:{_col(ncol - 1)}{self.filter_rows}"/>')
        out.append("</worksheet>")
        return "".join(out)


class Workbook:
    def __init__(self):
        self.sheets = []

    def sheet(self, name, widths=None):
        s = Sheet(name, widths)
        self.sheets.append(s)
        return s

    def save(self, path):
        n = len(self.sheets)
        ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/>'
              '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
              '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
              + "".join(f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
                        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
                        for i in range(n))
              + "</Types>")
        rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                "</Relationships>")
        wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
              + "".join(f'<sheet name="{escape(s.name)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>'
                        for i, s in enumerate(self.sheets))
              + "</sheets></workbook>")
        wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  + "".join(f'<Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i + 1}.xml"/>'
                            for i in range(n))
                  + f'<Relationship Id="rId{n + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                  "</Relationships>")
        styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                  '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                  '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.0"/></numFmts>'
                  '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
                  '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
                  '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
                  '<fill><patternFill patternType="solid"><fgColor rgb="FFE8EEF7"/><bgColor indexed="64"/></patternFill></fill></fills>'
                  '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
                  '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
                  '<cellXfs count="6">'
                  '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
                  '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
                  '<xf numFmtId="3" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                  '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                  '<xf numFmtId="10" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/>'
                  '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment wrapText="1" vertical="top"/></xf>'
                  "</cellXfs></styleSheet>")
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", ct)
            z.writestr("_rels/.rels", rels)
            z.writestr("xl/workbook.xml", wb)
            z.writestr("xl/_rels/workbook.xml.rels", wbrels)
            z.writestr("xl/styles.xml", styles)
            for i, s in enumerate(self.sheets):
                z.writestr(f"xl/worksheets/sheet{i + 1}.xml", s.xml())
