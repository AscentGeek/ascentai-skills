#!/usr/bin/env python3
"""compare.py · check_answer.py 시험 (표준 라이브러리 unittest).

실행:  python3 -m unittest discover -s skills/data-reading-rules/tests -v

fixture 는 실제 keyword_info 응답(2026-12-20 조회, gl=kr, ads_info)에서 키워드 몇 개만 추린 것이다.
  keyword_info_hair_whisky.json   탈모샴푸 추천(2025-09 구글 1,900 · 꺼진 달) · 띄어쓰기 병합 행("탈모 샴푸 가격")
                                  · 철자 변형 행("탈모 삼푸") · 구글 값이 48개월 내내 없는 "위스키 후기"
                                  · 돌아오지 않은 요청("탈모샴푸 세일")
  keyword_info_swim_padding.json  철자 변형 행("래시가드 추천", "패딩 추첨", "수용복") · 네이버 값이 없는 달(nv_code)
봉투의 source 필드는 저장소 훅(DaaS 문자열 차단)에 걸리므로 뺐다. 나머지는 응답 그대로다.
"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
import xml.dom.minidom
import zipfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
FX = HERE / "fixtures"
HAIR = FX / "keyword_info_hair_whisky.json"
SWIM = FX / "keyword_info_swim_padding.json"
sys.path.insert(0, str(SCRIPTS))

import compare  # noqa: E402
import check_answer  # noqa: E402

TODAY = date(2026, 12, 20)


def row(res, label, medium):
    return next(r for r in res["rows"] if r["label"] == label and r["medium"] == medium)


class CompareTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.res = compare.compute([HAIR, SWIM], base="2025-09", today=TODAY,
                                  groups={"래쉬가드": ["래쉬가드 추천", "래시가드 추천"],
                                          "탈모샴푸 묶음": ["탈모샴푸", "탈모샴푸 가격", "탈모샴푸 세일"]})

    def test_latest_month_and_basis_line(self):
        self.assertEqual(self.res["latest_month"], "2026-11")
        self.assertEqual(self.res["notes"], [])  # 2026-12-20 기준 지난달 = 2026-11 → 반영됨
        self.assertTrue(self.res["basis_line"].startswith("기준: 2025-09 단월"))
        self.assertIn("가장 최근 달 2026년 11월", self.res["basis_line"])

    def test_not_yet_reflected(self):
        res = compare.compute([HAIR], today=date(2027, 2, 3))
        self.assertEqual(res["base_month"], "2026-11")
        self.assertIn("2027년 1월 값은 아직 반영 전", res["notes"][0])

    def test_base_after_latest_is_on_hold(self):
        res = compare.compute([HAIR], base="2026-12", today=TODAY)
        self.assertIn("판단 유보", " ".join(res["notes"]))
        r = row(res, "탈모샴푸 추천", "total")
        self.assertIsNone(r["base"])
        self.assertTrue(any("판단 유보" in f for f in r["flags"]))

    def test_numbers(self):
        r = row(self.res, "탈모샴푸 추천", "total")
        self.assertEqual(r["base"], 10920)
        self.assertEqual(r["prev_month"], 22760)
        self.assertAlmostEqual(r["prev3_avg"], round((13350 + 21350 + 22760) / 3, 1))
        self.assertAlmostEqual(r["rm"], 10920 / 22760 - 1)
        self.assertEqual(r["dm"], 10920 - 22760)

    def test_dip_month_flagged(self):
        r = row(self.res, "탈모샴푸 추천", "gg")
        self.assertEqual(r["base"], 1900)  # 표시만 하고 계산에는 넣는다
        self.assertIn("수집 이상 가능: 2025-09(1,900)", r["flags"])
        self.assertFalse(any("수집 이상" in f for f in row(self.res, "탈모샴푸 추천", "nv")["flags"]))

    def test_missing_months_not_zero(self):
        r = row(self.res, "패딩 추첨", "nv")  # 2025-06~09 nv 키 없음(nv_code=1)
        self.assertIsNone(r["base"])
        self.assertIsNone(r["prev3_avg"])
        self.assertTrue(any("평균에서 뺀 달" in f and "응답에 없음" in f for f in r["flags"]))
        self.assertTrue(any("판단 유보" in f for f in r["flags"]))
        w = row(self.res, "위스키 후기", "gg")  # 48개월 내내 gg 없음
        self.assertIsNone(w["base"])
        notes = [m["note"] for m in self.res["monthly"] if m["keyword"] == "패딩 추첨" and m["month"] == "2025-06"]
        self.assertIn("네이버 응답에 없음(nv_code=1)", notes[0])

    def test_explicit_null_and_zero_gap(self):
        d = json.loads(HAIR.read_text(encoding="utf-8"))
        rec = next(r for r in d["data"] if r["keyword"] == "탈모샴푸 추천")
        for m in rec["monthly_volume"]:
            if m["month"] == "2025-08":
                m["nv"] = None          # 값이 null 로 온 달
            if m["month"] == "2025-07":
                m["total"] = 0          # 앞뒤 달이 큰데 0
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "x.json"
            p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            res = compare.compute([p], base="2025-09", today=TODAY)
        nv = row(res, "탈모샴푸 추천", "nv")
        self.assertEqual(nv["prev3_used"], 2)
        self.assertAlmostEqual(nv["prev3_avg"], round((6750 + 9250) / 2, 1))
        self.assertIsNone(nv["prev_month"])
        self.assertIn("평균에서 뺀 달: 2025-08(응답에 없음)", nv["flags"])
        tot = row(res, "탈모샴푸 추천", "total")
        self.assertEqual(tot["prev3_used"], 2)
        self.assertAlmostEqual(tot["prev3_avg"], round((13350 + 22760) / 2, 1))
        self.assertTrue(any("2025-07(0·앞뒤 달 큼 → 미수집)" in f for f in tot["flags"]))

    def test_google_bucket_one_step(self):
        r = row(self.res, "래쉬가드 추천", "gg")  # 2024-09 1,000 → 2025-09 880
        self.assertEqual((r["yoy"], r["base"]), (1000, 880))
        self.assertIn("구간 값 한 칸(전년비)", r["flags"])
        self.assertNotIn("구간 값 한 칸(전월비)", r["flags"])  # 4,400 → 880 은 여러 칸

    def test_requested_vs_returned(self):
        rel = {r["returned"]: (r["relation"], r["requested"]) for r in self.res["relations"]}
        self.assertEqual(rel["래시가드 추천"], ("spelling", "래쉬가드 추천"))
        self.assertEqual(rel["패딩 추첨"], ("spelling", "패딩 추천"))
        self.assertEqual(rel["수용복"], ("spelling", "수영복"))
        self.assertEqual(rel["탈모 삼푸"], ("spelling", "탈모샴푸"))
        self.assertEqual(rel["탈모 샴푸 가격"], ("spacing", "탈모샴푸 가격"))
        miss = {m["requested"]: m["merged_into"] for m in self.res["missing"]}
        self.assertEqual(miss, {"탈모샴푸 가격": "탈모 샴푸 가격", "탈모샴푸 세일": None})
        md = compare.to_markdown(self.res)
        self.assertIn("래시가드 추천 [철자 변형 행 · 요청 '래쉬가드 추천']", md)
        self.assertIn("요청 '탈모샴푸 세일' · 응답에 없음", md)
        self.assertTrue(md.rstrip().splitlines()[-1].startswith("기준: "))

    def test_groups_do_not_add_variants(self):
        g = row(self.res, "래쉬가드", "gg")
        self.assertEqual(g["base"], 880)  # 래시가드 추천(같은 구글 값 880)을 더하지 않았다
        self.assertTrue(any("철자 변형 행이라 합에서 뺌" in f for f in g["flags"]))
        h = row(self.res, "탈모샴푸 묶음", "total")
        self.assertEqual(h["base"], 60400 + 31)  # 탈모샴푸 + 띄어쓰기 병합 행 한 번
        self.assertTrue(any("응답에 없음(합에서 빠짐)" in f for f in h["flags"]))

    def test_xlsx(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "out.xlsx"
            compare.to_xlsx(self.res, p)
            with zipfile.ZipFile(p) as z:
                for n in z.namelist():
                    if n.endswith(".xml") or n.endswith(".rels"):
                        xml.dom.minidom.parseString(z.read(n))
                wb = z.read("xl/workbook.xml").decode()
                s4 = z.read("xl/worksheets/sheet4.xml").decode()
                s2 = z.read("xl/worksheets/sheet2.xml").decode()
        for name in ("요약표", "월별 원자료", "계산식", "조회기록"):
            self.assertIn(f'name="{name}"', wb)
        self.assertIn("2026-12-20T07:15:11.590Z", s4)
        self.assertIn("<v>4</v>", s4)  # total_cost 2 + 2
        self.assertIn("패딩 추첨", s2)

    def test_bare_data_list(self):
        d = json.loads(SWIM.read_text(encoding="utf-8"))["data"]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "download.json"
            p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            res = compare.compute([p], today=TODAY)
        self.assertTrue(all(r["relation"] == "unknown" for r in res["relations"]))
        self.assertIsNone(res["cost_sum"])
        self.assertEqual(res["cost_files_without_meta"], ["download.json"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "o.xlsx"
            js = Path(t) / "o.json"
            p = subprocess.run([sys.executable, str(SCRIPTS / "compare.py"), str(HAIR), str(SWIM),
                                "--base", "2025-09", "--xlsx", str(out), "--json", str(js),
                                "--today", "2026-12-20"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out.exists())
            self.assertEqual(json.loads(js.read_text(encoding="utf-8"))["base_month"], "2025-09")
        self.assertIn("| 탈모샴푸 추천 | 구글 |", p.stdout)


class CheckAnswerTest(unittest.TestCase):
    def run_check(self, name):
        return check_answer.check([HAIR, SWIM], (FX / name).read_text(encoding="utf-8"))

    def test_good_answer(self):
        r = self.run_check("answer_good.md")
        self.assertEqual(r["unmatched"], [], r["unmatched"])
        self.assertEqual(r["numbers_checked"], 12)
        self.assertTrue(r["latest_month_mentioned"])
        self.assertTrue(r["basis_line_present"])
        self.assertTrue(r["basis_line_has_latest_month"])
        self.assertEqual(r["null_as_zero"], {"cells": [], "calculations": []})
        ev = {m["text"]: m["evidence"] for m in r["matched"]}
        self.assertEqual(ev["1,900"], "탈모샴푸 추천 구글 2025-09 원값")
        self.assertEqual(ev["-52.0%"], "탈모샴푸 추천 합계 2025-09 전월비 증감률")
        self.assertEqual(ev["19,153"], "탈모샴푸 추천 합계 2025-06~2025-08 평균")
        self.assertEqual(ev["3만"], "탈모샴푸 추천 합계 2026-11 원값")  # "약 3만 건 수준" · 반올림 허용

    def test_dates_and_list_numbers_filtered(self):
        r = self.run_check("answer_good.md")
        texts = [m["text"] for m in r["matched"] + r["unmatched"]]
        for t in ("2026", "2025", "11", "9", "1", "2", "3"):
            self.assertNotIn(t, texts)
        reasons = {f["reason"] for f in r["filtered"]}
        self.assertTrue({"날짜·기간", "순번"} <= reasons)

    def test_bad_answer(self):
        r = self.run_check("answer_bad.md")
        self.assertEqual(sorted(u["text"] for u in r["unmatched"]), ["+250%", "45,000"])
        self.assertFalse(r["latest_month_mentioned"])
        self.assertFalse(r["basis_line_present"])
        cells = r["null_as_zero"]["cells"]
        self.assertEqual([(c["keyword"], c["month"], c["where"]) for c in cells], [("패딩 추첨", "2025-06", "표")])
        calc = r["null_as_zero"]["calculations"]
        self.assertEqual([c["text"] for c in calc], ["2,043"])
        self.assertIn("값 없는 달을 0 으로 침", calc[0]["evidence"])

    def test_cli_strict(self):
        p = subprocess.run([sys.executable, str(SCRIPTS / "check_answer.py"), str(HAIR), str(SWIM),
                            "--answer", str(FX / "answer_bad.md"), "--strict"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn('"unmatched"', p.stdout)
        p = subprocess.run([sys.executable, str(SCRIPTS / "check_answer.py"), str(HAIR), str(SWIM),
                            "--answer", str(FX / "answer_good.md"), "--strict"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout[-500:])


if __name__ == "__main__":
    unittest.main()
