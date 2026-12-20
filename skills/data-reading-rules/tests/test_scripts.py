#!/usr/bin/env python3
"""compare.py · check_answer.py 시험 (표준 라이브러리 unittest).

실행:  python3 -m unittest discover -s skills/data-reading-rules/tests -v

fixture 는 실제 keyword_info 응답(2026-12-20 조회, gl=kr, ads_info)에서 키워드 몇 개만 추린 것이다.
  keyword_info_hair_whisky.json   탈모샴푸 추천(2025-09 구글 1,900 · 꺼진 달) · 띄어쓰기 병합 행("탈모 샴푸 가격")
                                  · 철자 변형 행("탈모 삼푸") · 구글 값이 48개월 내내 없는 "위스키 후기"
                                  · 돌아오지 않은 요청("탈모샴푸 세일")
  keyword_info_swim_padding.json  철자 변형 행("래시가드 추천", "패딩 추첨", "수용복") · 네이버 값이 없는 달(nv_code)
봉투의 source 필드는 저장소 훅(DaaS 문자열 차단)에 걸리므로 뺐다. 나머지는 응답 그대로다.
답 fixture(answer_*.md)는 이 값들로 직접 쓴 시험용 문장이다.
"""
import copy
import json
import subprocess
import sys
import tempfile
import time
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
MONTHS = ["2026-09", "2026-10", "2026-11"]
BASE = ("2026-06", "2026-08")


def row(res, label, medium, month=None):
    month = month or res["months"][-1]
    return next(r for r in res["rows"] if r["label"] == label and r["medium"] == medium and r["month"] == month)


def write_json(dirpath, name, obj):
    p = Path(dirpath) / name
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return p


def xlsx_parts(path):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith(".xml") or n.endswith(".rels"):
                xml.dom.minidom.parseString(z.read(n))
        return {n: z.read(n).decode() for n in z.namelist()}


class CompareSingleMonthTest(unittest.TestCase):
    """비교 월 하나(--base) · 기준 구간 기본값 = 앞 3개월"""

    @classmethod
    def setUpClass(cls):
        cls.res = compare.compute([HAIR, SWIM], base="2025-09", today=TODAY,
                                  groups={"래쉬가드": ["래쉬가드 추천", "래시가드 추천"],
                                          "탈모샴푸 묶음": ["탈모샴푸", "탈모샴푸 가격", "탈모샴푸 세일"]})

    def test_latest_month_and_basis_line(self):
        self.assertEqual(self.res["latest_month"], "2026-11")
        self.assertEqual(self.res["notes"], [])  # 2026-12-20 기준 지난달 = 2026-11 → 반영됨
        self.assertEqual(self.res["baseline"], ["2025-06", "2025-08"])
        self.assertTrue(self.res["basis_line"].startswith("기준: 기준 구간 2025-06~08 월평균 대 2025-09 단월"))
        self.assertIn("가장 최근 달 2026년 11월", self.res["basis_line"])

    def test_not_yet_reflected(self):
        res = compare.compute([HAIR], today=date(2027, 2, 3))
        self.assertEqual(res["months"], ["2026-11"])
        self.assertIn("2027년 1월 값은 아직 반영 전", res["notes"][0])

    def test_month_after_latest_is_on_hold(self):
        res = compare.compute([HAIR], base="2026-12", today=TODAY)
        self.assertIn("판단 유보", " ".join(res["notes"]))
        r = row(res, "탈모샴푸 추천", "total")
        self.assertIsNone(r["value"])
        self.assertTrue(any("판단 유보" in f for f in r["flags"]))

    def test_numbers(self):
        r = row(self.res, "탈모샴푸 추천", "total")
        self.assertEqual(r["value"], 10920)
        self.assertEqual(r["prev_month_value"], 22760)
        self.assertAlmostEqual(r["baseline_avg"], round((13350 + 21350 + 22760) / 3, 1))
        self.assertAlmostEqual(r["r_prev"], 10920 / 22760 - 1)
        self.assertEqual(r["d_prev"], 10920 - 22760)

    def test_dip_month_flagged(self):
        r = row(self.res, "탈모샴푸 추천", "gg")
        self.assertEqual(r["value"], 1900)  # 표시만 하고 계산에는 넣는다
        self.assertIn("수집 이상 가능: 2025-09(1,900)", r["flags"])
        self.assertFalse(any("수집 이상" in f for f in row(self.res, "탈모샴푸 추천", "nv")["flags"]))

    def test_missing_months_not_zero(self):
        r = row(self.res, "패딩 추첨", "nv")  # 2025-06~09 nv 키 없음(nv_code=1)
        self.assertIsNone(r["value"])
        self.assertIsNone(r["baseline_avg"])
        self.assertTrue(any("기준 구간에서 뺀 달" in f and "응답에 없음" in f for f in r["flags"]))
        self.assertTrue(any("판단 유보" in f for f in r["flags"]))
        self.assertIsNone(row(self.res, "위스키 후기", "gg")["value"])  # 48개월 내내 gg 없음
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
            res = compare.compute([write_json(t, "x.json", d)], base="2025-09", today=TODAY)
        nv = row(res, "탈모샴푸 추천", "nv")
        self.assertEqual(nv["baseline_used"], 2)
        self.assertAlmostEqual(nv["baseline_avg"], round((6750 + 9250) / 2, 1))
        self.assertIsNone(nv["prev_month_value"])
        self.assertIn("기준 구간에서 뺀 달: 2025-08(응답에 없음)", nv["flags"])
        tot = row(res, "탈모샴푸 추천", "total")
        self.assertEqual(tot["baseline_used"], 2)
        self.assertAlmostEqual(tot["baseline_avg"], round((13350 + 22760) / 2, 1))
        self.assertTrue(any("2025-07(0·앞뒤 달 큼 → 미수집)" in f for f in tot["flags"]))

    def test_google_bucket_one_step(self):
        r = row(self.res, "래쉬가드 추천", "gg")  # 2024-09 1,000 → 2025-09 880
        self.assertEqual((r["yoy_value"], r["value"]), (1000, 880))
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
        self.assertEqual(g["value"], 880)  # 래시가드 추천(같은 구글 값 880)을 더하지 않았다
        self.assertTrue(any("철자 변형 행이라 합에서 뺌" in f for f in g["flags"]))
        h = row(self.res, "탈모샴푸 묶음", "total")
        self.assertEqual(h["value"], 60400 + 31)  # 탈모샴푸 + 띄어쓰기 병합 행 한 번
        self.assertTrue(any("응답에 없음(합에서 빠짐)" in f for f in h["flags"]))

    def test_bare_data_list(self):
        d = json.loads(SWIM.read_text(encoding="utf-8"))["data"]
        with tempfile.TemporaryDirectory() as t:
            res = compare.compute([write_json(t, "download.json", d)], today=TODAY)
        self.assertTrue(all(r["relation"] == "unknown" for r in res["relations"]))
        self.assertIsNone(res["cost_sum"])
        self.assertEqual(res["cost_files_without_meta"], ["download.json"])
        md = compare.to_markdown(res)
        self.assertIn("요청 키워드 목록이 없는 파일", md)
        self.assertNotIn("[요청 목록 모름", md)  # 행마다 붙이지 않는다


class CompareBaselineMonthsTest(unittest.TestCase):
    """사용자 지정 기준 구간 + 비교 월 여러 개"""

    @classmethod
    def setUpClass(cls):
        cls.res = compare.compute([HAIR, SWIM], months=MONTHS, baseline=BASE, today=TODAY,
                                  groups={"탈모샴푸 묶음": ["탈모샴푸", "탈모샴푸 가격"]})

    def test_each_month_against_baseline(self):
        avg = (16280 + 15360 + 18620) / 3
        for m, v, prev, yoy in (("2026-09", 19250, 18620, 10920), ("2026-10", 48210, 19250, 20710),
                                ("2026-11", 29380, 48210, 16240)):
            r = row(self.res, "탈모샴푸 추천", "total", m)
            self.assertEqual(r["baseline"], "2026-06~2026-08")
            self.assertAlmostEqual(r["baseline_avg"], round(avg, 1))
            self.assertEqual(r["value"], v)
            self.assertAlmostEqual(r["d_base"], round(v - avg, 1))
            self.assertAlmostEqual(r["r_base"], v / avg - 1)
            self.assertAlmostEqual(r["r_prev"], v / prev - 1)
            self.assertAlmostEqual(r["r_yoy"], v / yoy - 1)
        media = {r["medium"] for r in self.res["rows"] if r["label"] == "탈모샴푸 추천"}
        self.assertEqual(media, {"gg", "nv", "total"})
        self.assertIn("기준: 기준 구간 2026-06~08 월평균 대 2026-09, 2026-10, 2026-11 각각", self.res["basis_line"])

    def test_group_same_way(self):
        r = row(self.res, "탈모샴푸 묶음", "total", "2026-10")
        self.assertEqual(r["value"], 49530 + 182)  # 탈모샴푸 + 탈모 샴푸 가격
        self.assertIsNotNone(r["r_base"])
        self.assertIsNotNone(r["r_yoy"])

    def test_baseline_missing_month_excluded_from_denominator(self):
        d = json.loads(HAIR.read_text(encoding="utf-8"))
        rec = next(r for r in d["data"] if r["keyword"] == "탈모샴푸 추천")
        for m in rec["monthly_volume"]:
            if m["month"] == "2026-07":
                del m["nv"], m["total"]
                m["nv_code"] = 1
        with tempfile.TemporaryDirectory() as t:
            res = compare.compute([write_json(t, "x.json", d)], months=MONTHS, baseline=BASE, today=TODAY)
        r = row(res, "탈모샴푸 추천", "total", "2026-09")
        self.assertEqual((r["baseline_used"], r["baseline_n"]), (2, 3))
        self.assertAlmostEqual(r["baseline_avg"], (16280 + 18620) / 2)
        self.assertIn("기준 구간에서 뺀 달: 2026-07(응답에 없음)", r["flags"])

    def test_seasonality(self):
        s = next(x for x in self.res["seasonality"] if x["label"] == "탈모샴푸 추천" and x["medium"] == "total")
        years = {y["baseline"]: y for y in s["years"]}
        self.assertEqual(set(years), {"2026-06~2026-08", "2025-06~2025-08", "2024-06~2024-08", "2023-06~2023-08"})
        y25 = years["2025-06~2025-08"]
        self.assertAlmostEqual(y25["months"][0]["ratio"], 10920 / ((13350 + 21350 + 22760) / 3) - 1)
        oct26 = years["2026-06~2026-08"]["months"][1]
        past_oct = [years[k]["months"][1]["ratio"] for k in years if k != "2026-06~2026-08"]
        self.assertAlmostEqual(oct26["past_max"], max(past_oct))
        self.assertAlmostEqual(oct26["past_min"], min(past_oct))
        self.assertFalse(oct26["within_past_range"])  # 2026-10 +187.8% 는 과거 범위 밖
        self.assertLess(oct26["past_max"], 0.25)

    def test_xlsx(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "out.xlsx"
            compare.to_xlsx(self.res, p)
            parts = xlsx_parts(p)
        wb = parts["xl/workbook.xml"]
        names = [n for n in ("요약표", "월별 원자료", "계산식", "조회기록", "최근 24개월", "계절성")]
        for i, name in enumerate(names):
            self.assertIn(f'name="{name}" sheetId="{i + 1}"', wb)  # 네 시트가 앞에 그대로
        self.assertIn("2026-12-20T07:15:11.590Z", parts["xl/worksheets/sheet4.xml"])
        self.assertIn("<v>4</v>", parts["xl/worksheets/sheet4.xml"])  # total_cost 2 + 2
        trend = parts["xl/worksheets/sheet5.xml"]
        self.assertIn("2024-12", trend)
        self.assertIn("2026-11", trend)
        self.assertNotIn(">2024-11<", trend)  # 24개월만
        self.assertIn("<autoFilter", parts["xl/worksheets/sheet1.xml"])
        self.assertIn("2026-06~2026-08", parts["xl/worksheets/sheet1.xml"])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as t:
            out, js = Path(t) / "o.xlsx", Path(t) / "o.json"
            p = subprocess.run([sys.executable, str(SCRIPTS / "compare.py"), str(HAIR), str(SWIM),
                                "--baseline", "2026-06:2026-08", "--months", "2026-09,2026-10,2026-11",
                                "--xlsx", str(out), "--json", str(js), "--today", "2026-12-20"],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertTrue(out.exists())
            self.assertEqual(json.loads(js.read_text(encoding="utf-8"))["months"], MONTHS)
        self.assertIn("| 탈모샴푸 추천 | 합계 | 16,753 | 19,250 (+14.9%) | 48,210 (+187.8%) | 29,380 (+75.4%) |", p.stdout)
        self.assertIn("계절성", p.stdout)
        bad = subprocess.run([sys.executable, str(SCRIPTS / "compare.py"), str(HAIR), "--baseline", "2026-08:2026-06"],
                             capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)


class CompareScaleTest(unittest.TestCase):
    """키워드 150개 이상 · 여러 파일에 같은 키워드"""

    def test_many_keywords_and_groups(self):
        d = json.loads(HAIR.read_text(encoding="utf-8"))
        src = [r for r in d["data"] if r["keyword"] == "탈모샴푸 추천"][0]
        recs = []
        for i in range(160):
            r = copy.deepcopy(src)
            r["keyword"] = f"시험 키워드 {i:03d}"
            for m in r["monthly_volume"]:
                m["total"] = m["total"] + i
            recs.append(r)
        groups = {"앞 80개": [f"시험 키워드 {i:03d}" for i in range(80)],
                  "뒤 80개": [f"시험 키워드 {i:03d}" for i in range(80, 160)]}
        with tempfile.TemporaryDirectory() as t:
            a = write_json(t, "a.json", recs[:100])
            b = write_json(t, "b.json", recs[90:])          # 90~99 는 두 파일에 다 있다
            t0 = time.time()
            res = compare.compute([a, b], months=MONTHS, baseline=BASE, groups=groups, today=TODAY)
            compare.to_xlsx(res, Path(t) / "big.xlsx")
            took = time.time() - t0
        self.assertEqual(res["keyword_count"], 160)
        self.assertEqual(len(res["duplicates"]), 10)
        self.assertEqual(len(res["rows"]), (160 + 2) * 3 * 3)
        g = row(res, "앞 80개", "total", "2026-10")
        self.assertEqual(g["value"], sum(48210 + i for i in range(80)))
        self.assertLess(took, 20)
        md = compare.to_markdown(res, md_max=30)
        self.assertIn("키워드 160개 중 30개만 보였다", md)
        self.assertIn("앞 80개 (묶음)", md)
        self.assertIn("여러 파일에 같은 키워드", md)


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

    def test_baseline_answer(self):
        r = self.run_check("answer_baseline.md")
        self.assertEqual(r["unmatched"], [], r["unmatched"])
        ev = {(m["line"], m["text"]): m["evidence"] for m in r["matched"]}
        # (b) 근처에 적힌 기준 구간(6~8월) 평균 대비 증감률·배수
        self.assertEqual(ev[(3, "+187.8%")], "탈모샴푸 추천 합계 2026-10 vs 2026-06~2026-08 평균 증감률")
        self.assertEqual(ev[(3, "16,753")], "탈모샴푸 추천 합계 2026-06~2026-08 평균")
        self.assertEqual(ev[(4, "2.88배")], "탈모샴푸 추천 합계 2026-10 ÷ 2026-06~2026-08 평균 배수")
        # 목록의 마지막 단위를 앞 숫자에도 붙인다 (1.30·4.35·2.39배)
        self.assertEqual(ev[(5, "1.30")], "탈모샴푸 추천 구글 2026-09 ÷ 2026-06~2026-08 평균 배수")
        self.assertEqual(ev[(5, "4.35")], "탈모샴푸 추천 구글 2026-10 ÷ 2026-06~2026-08 평균 배수")
        # 표 안 줄: 키워드는 표 위 제목에서, 연도는 그 줄에서
        self.assertEqual(ev[(15, "+8.1%")], "탈모샴푸 추천 합계 2025-10 vs 2025-06~2025-08 평균 증감률")
        self.assertEqual(ev[(14, "+20.8%")], "탈모샴푸 추천 합계 2024-10 vs 2024-06~2024-08 평균 증감률")

    def test_ranges_filtered(self):
        r = self.run_check("answer_baseline.md")
        filtered = [f["text"] for f in r["filtered"]]
        for t in ("6~8월", "9~11월", "9→10월", "2024·2025년", "2026-06~08"):
            self.assertIn(t, filtered)
        nums = [m["text"] for m in r["matched"] + r["unmatched"] + r["unverifiable"]]
        for t in ("6", "8", "9", "10", "2024", "2025", "2026"):
            self.assertNotIn(t, nums)

    def test_unverifiable_kept_apart(self):
        r = self.run_check("answer_baseline.md")
        uv = {(u["text"], u["reason"]) for u in r["unverifiable"]}
        self.assertIn(("+6", "범위로 적은 요약 통계"), uv)
        self.assertIn(("26%", "범위로 적은 요약 통계"), uv)
        self.assertIn(("4.37", "keyword_info 밖 도구(경로·클러스터·이슈)의 숫자"), uv)
        self.assertFalse({u["text"] for u in r["unverifiable"]} & {u["text"] for u in r["unmatched"]})

    def test_more_filters(self):
        text = ("- 전시는 10/15~20, 팝업은 10/14~10/28 에 열렸다.\n"
                "- 경로 스냅샷 3m·12m 을 봤다.\n"
                "- 대표어 3개를 요청했는데 2행이 돌아왔다.\n"
                "- 집계 대상은 2026-06·07·08 이다.\n")
        nums, filtered = check_answer.extract_numbers(text, set())
        self.assertEqual([n["text"] for n in nums], [])
        self.assertTrue(any(f["text"] == "10/15~20" for f in filtered))
        self.assertTrue(any(f["text"] == "2026-06·07·08" for f in filtered))

    def test_cli_strict(self):
        p = subprocess.run([sys.executable, str(SCRIPTS / "check_answer.py"), str(HAIR), str(SWIM),
                            "--answer", str(FX / "answer_bad.md"), "--strict"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertIn('"unmatched"', p.stdout)
        for name in ("answer_good.md", "answer_baseline.md"):
            p = subprocess.run([sys.executable, str(SCRIPTS / "check_answer.py"), str(HAIR), str(SWIM),
                                "--answer", str(FX / name), "--strict"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout[-500:])


if __name__ == "__main__":
    unittest.main()
