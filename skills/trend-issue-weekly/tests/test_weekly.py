"""단위 시험 · 표준 unittest. 표본은 tests/fixtures 의 가상 자료(하늘 AI)다.

    python3 -m unittest discover -s skills/trend-issue-weekly/tests -v
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
FX = os.path.join(HERE, "fixtures")
CLI = os.path.join(SKILL, "scripts", "weekly.py")
sys.path.insert(0, os.path.join(SKILL, "scripts"))

from wklib import build as buildmod  # noqa: E402
from wklib import diff as diffmod  # noqa: E402
from wklib import gt as gtmod  # noqa: E402
from wklib import plan as planmod  # noqa: E402
from wklib import pool as poolmod  # noqa: E402
from wklib import select as selmod  # noqa: E402
from wklib import state as statemod  # noqa: E402
from wklib import text  # noqa: E402

def readj(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


RULES = readj(os.path.join(SKILL, "config", "select_rules.json"))


def fx(name):
    return os.path.join(FX, name)


def pool():
    return poolmod.load_tsv(fx("pool_sample.tsv"), RULES["group_map"])


def notes():
    return readj(fx("notes_sample.json"))


def by_name(sel):
    return {c["name"]: c for c in sel["candidates"]}


class TextTest(unittest.TestCase):
    def test_compact(self):
        self.assertEqual(text.compact("클로드 듀엣"), text.compact("클로드듀엣"))
        self.assertEqual(text.compact("Meta  Muse"), "metamuse")

    def test_bucket(self):
        self.assertEqual(text.bucket_to_volume("5만+"), 50000)
        self.assertEqual(text.bucket_to_volume("2천+"), 2000)
        self.assertEqual(text.bucket_to_volume("50000+"), 50000)
        self.assertEqual(text.bucket_to_volume("100만+"), 1000000)
        self.assertEqual(text.bucket_label(50000), "5만+")
        self.assertEqual(text.bucket_label(2000), "2천+")
        self.assertEqual(text.bucket_label(500), "500+")

    def test_meaningful(self):
        common = {"ai", "무료"}
        self.assertFalse(text.meaningful("약", common))       # 한 글자
        self.assertFalse(text.meaningful("ai", common))       # 흔한 말
        self.assertFalse(text.meaningful("kt", set()))        # 라틴 두 글자
        self.assertTrue(text.meaningful("하늘", common))
        self.assertTrue(text.meaningful("nova", common))

    def test_slug_ascii(self):
        self.assertEqual(text.slug("meta muse"), "meta-muse")
        s = text.slug("하늘 ai")
        self.assertTrue(s.isascii() and s.startswith("i"))
        self.assertEqual(s, text.slug("하늘ai"))


class GtTest(unittest.TestCase):
    def test_load_both_shapes(self):
        p, n = gtmod.load(fx("gt_prev_sample.json")), gtmod.load(fx("gt_now_sample.json"))
        a = {i["keyword"]: i for i in p["items"]}
        self.assertEqual(a["하늘 ai"]["volume"], 50000)
        self.assertTrue(a["하늘 ai"]["active"])
        self.assertFalse(a["피망"]["active"])
        self.assertIsNone(a["하늘 ai"]["growth"])
        self.assertFalse(p["has_growth"])
        b = {i["keyword"]: i for i in n["items"]}
        self.assertEqual(b["하늘 ai"]["growth"], 1000)
        self.assertEqual(b["하늘 ai"]["bucket"], "5만+")
        self.assertTrue(n["has_growth"])

    def test_parse_page(self):
        row = ["키워드", None, "KR", [1765600000], None, None, 2000, None, 400, ["키워드", "키워드 뜻"], [18], [["n"]]]
        html = "<script>AF_initDataCallback({key: 'ds:0', hash: '1', data:%s, sideChannel: {}});</script>" % json.dumps(
            [None, [row, row]])
        rows = gtmod.parse_page(html)
        self.assertEqual(len(rows), 2)
        items = gtmod.rows_to_items(rows, gtmod.dt.timezone.utc)
        self.assertEqual(items[0]["volume"], 2000)
        self.assertTrue(items[0]["active"])
        self.assertIsNone(gtmod.parse_page("<html>no block</html>"))


class SelectTest(unittest.TestCase):
    def setUp(self):
        self.now = gtmod.load(fx("gt_now_sample.json"))
        self.sel = selmod.select(self.now, pool(), RULES)
        self.c = by_name(self.sel)

    def test_exact_is_keep(self):
        c = self.c["하늘 ai"]
        self.assertEqual((c["status"], c["level"], c["group"]), ("keep", 3, "우리"))
        self.assertIn("풀 키워드 '하늘 ai'와 같음", c["reasons"][0])

    def test_contains_pool_keyword(self):
        c = self.c["구름챗 에이전트"]
        self.assertEqual((c["status"], c["level"], c["group"]), ("keep", 2, "경쟁"))
        self.assertEqual(c["merged"], ["구름챗 에이전트", "구름챗에이전트"])  # 띄어쓰기만 다름 → 합침

    def test_related_phrase_needs_judgement(self):
        c = self.c["노바"]
        self.assertEqual((c["status"], c["level"]), ("needs_judgement", 1.5))
        self.assertIn("nova", [x["keyword"] for x in c["possible_same"]])     # 한글↔라틴, 같은 시각
        self.assertNotIn("미스터트롯", [x["keyword"] for x in c["possible_same"]])  # 같은 글자 체계는 제안 안 함

    def test_noise_and_weak_category(self):
        self.assertNotIn("로또 1등", self.c)
        self.assertIn("로또 1등", [d["keyword"] for d in self.sel["dropped"]])
        c = self.c["별빛 콘서트"]
        self.assertEqual(c["status"], "needs_judgement")
        self.assertTrue(any("한 단계 낮춤" in r for r in c["reasons"]))

    def test_single_char_and_one_way_related(self):
        self.assertNotIn("약", self.c)
        self.assertEqual(self.c["하늘 ai"]["merged"], ["하늘 ai"])  # 묶인 검색어의 '카카오'를 끌어오지 않음

    def test_token_superset_merge(self):
        groups = selmod.cluster(self.now["items"], RULES)
        names = [[self.now["items"][j]["keyword"] for j in g] for g in groups]
        self.assertIn(["nova", "meta nova"], names)

    def test_decisions(self):
        dec = {"keep": ["노바"], "drop": ["별빛 콘서트"], "aliases": [["노바", "nova"]], "group": {"노바": "경쟁"}}
        s = selmod.select(self.now, pool(), RULES, decisions=dec)
        c = by_name(s)
        self.assertEqual(c["노바"]["status"], "keep")
        self.assertEqual(c["노바"]["group"], "경쟁")
        self.assertEqual(c["노바"]["merged"], ["노바", "nova", "meta nova"])
        self.assertNotIn("별빛 콘서트", c)

    def test_prior_week_keeps(self):
        prior = [{"name": "노바", "merged": ["노바", "nova"], "group": "경쟁", "verdict": "경쟁 출시"}]
        c = by_name(selmod.select(self.now, pool(), RULES, prior=prior))
        self.assertEqual((c["노바"]["status"], c["노바"]["group"]), ("keep", "경쟁"))


class PlanTest(unittest.TestCase):
    def test_plan_and_caps(self):
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES,
                            decisions={"keep": ["노바"], "aliases": [["노바", "nova"]]})
        p = planmod.plan(sel, RULES)
        seeds = [s["seed"] for s in p["seeds"]]
        self.assertIn("하늘 ai", seeds)
        self.assertIn("노바", seeds)
        self.assertNotIn("nova", seeds)  # 이슈당 1개
        self.assertEqual(p["lima_estimate"], 2 * len(seeds))
        self.assertTrue(all(s["call"]["limit"] == 100 and s["call"]["period_days"] == 7 for s in p["seeds"]))
        self.assertEqual(p["seeds"][0]["call"]["skill_desc"]["name"], "lm-trend-issue-weekly")
        self.assertTrue(p["pending_judgement"])  # 별빛 콘서트 등 판정 대기

        rules = copy.deepcopy(RULES)
        rules["plan"]["max_seeds_total"] = 1
        self.assertEqual(planmod.plan(sel, rules)["calls"], 1)

    def test_fallback(self):
        p = planmod.plan_fallback(pool(), RULES)
        seeds = [s["seed"] for s in p["seeds"]]
        self.assertEqual(seeds[:2], ["하늘 ai", "하늘봇"])
        self.assertIn("구름챗", seeds)
        self.assertNotIn("하늘 ai 라운지", seeds)  # 세 단어 이상은 이름이 아님
        self.assertNotIn("ai 비서", seeds)        # 카테고리 묶음은 씨앗 아님


class DiffTest(unittest.TestCase):
    def test_statuses(self):
        prev = [{"name": "A", "merged": ["A"], "volume": 1000, "bucket": "1천+", "active": True},
                {"name": "B", "merged": ["B"], "volume": 5000, "bucket": "5천+", "active": True},
                {"name": "C", "merged": ["C"], "volume": 500, "bucket": "500+", "active": True},
                {"name": "뮤즈", "merged": ["뮤즈"], "volume": 20000, "bucket": "2만+", "active": True}]
        cur = [{"name": "A", "merged": ["A"], "volume": 2000, "bucket": "2천+", "active": True},
               {"name": "B", "merged": ["B"], "volume": 5000, "bucket": "5천+", "active": False},
               {"name": "D", "merged": ["D"], "volume": 200, "bucket": "200+", "active": True},
               {"name": "MUSE", "merged": ["MUSE"], "volume": 20000, "bucket": "2만+", "active": True}]
        out, gone = diffmod.compare(prev, cur, aliases=[["뮤즈", "muse"]])
        st = {i["name"]: i["status"] for i in out}
        self.assertEqual(st, {"A": "계속", "B": "잦아듦", "D": "새로 뜸", "MUSE": "계속"})
        self.assertEqual([g["name"] for g in gone], ["C"])
        self.assertEqual(out[0]["change"], "up")
        cur[0]["volume"] = 500
        out, _ = diffmod.compare(prev, cur)
        self.assertEqual(out[0]["status"], "잦아듦")  # 구간이 줄면 잦아듦

    def test_first_week(self):
        out, gone = diffmod.compare(None, [{"name": "A", "merged": ["A"]}])
        self.assertEqual(out[0]["status"], "비교 없음")
        self.assertEqual(gone, [])


class StateTest(unittest.TestCase):
    def test_roundtrip_and_escape(self):
        st = statemod.new_state("하늘 AI", pool=[{"keyword": "</pre><script>x</script>", "group": "우리"}])
        page = statemod.embed('<div></div><pre class="state" id="state" hidden>/*STATE*/</pre>', st)
        self.assertNotIn("<script>x", page)
        self.assertEqual(statemod.extract(page), st)

    def test_reembed_existing(self):
        st = statemod.new_state("x")
        page = statemod.embed('<pre id="state">/*STATE*/</pre>', st)
        st["brand"] = "y"
        self.assertEqual(statemod.extract(statemod.embed(page, st))["brand"], "y")

    def test_v1_upgrade(self):
        d = {"brand": "x", "state": {"version": 1, "weeks": [{"week": ["2026-12-09", "2026-12-16"], "issues": [
            {"name": "뮤즈", "group": "경쟁", "verdict": "경쟁 출시", "volume": 50000, "active": True}]}]}}
        page = '<pre class="state" id="state" hidden></pre><script>\nconst D = %s;\nconst esc = 1;\n</script>' % (
            json.dumps(d, ensure_ascii=False).replace("</", "<\\/"))
        st = statemod.extract(page)
        self.assertEqual(st["version"], 2)
        self.assertEqual(st["weeks"][0]["end"], "2026-12-16")
        self.assertEqual(st["weeks"][0]["issues"][0]["bucket"], "5만+")
        self.assertEqual(st["weeks"][0]["issues"][0]["merged"], ["뮤즈"])

    def test_missing(self):
        with self.assertRaises(statemod.StateError):
            statemod.extract("<html>nothing</html>")

    def test_week_cap_and_replace(self):
        st = statemod.new_state(max_weeks=3)
        for d in range(1, 6):
            statemod.add_week(st, {"start": "2026-11-%02d" % d, "end": "2026-12-%02d" % d, "issues": []})
        self.assertEqual([w["end"] for w in st["weeks"]], ["2026-12-03", "2026-12-04", "2026-12-05"])
        statemod.add_week(st, {"start": "x", "end": "2026-12-05", "issues": [{"name": "A"}]})
        self.assertEqual(len(st["weeks"]), 3)
        self.assertEqual(st["weeks"][-1]["issues"][0]["name"], "A")
        self.assertEqual(statemod.last_week(st, before_end="2026-12-05")["end"], "2026-12-04")

    def test_aliases_merge(self):
        st = statemod.new_state()
        statemod.merge_aliases(st, [["뮤즈", "muse"], ["muse", "meta muse"], ["solo"]])
        self.assertEqual(st["aliases"], [["뮤즈", "muse", "meta muse"]])

    def test_volumes_from_ki(self):
        rows = [{"keyword": "a", "monthly_volume": [{"month": "2026-10", "total": 5}, {"month": "2026-11", "total": 7}]},
                {"keyword": "b", "monthly_volume": [{"month": "2026-10", "gg": 0}]}]
        self.assertEqual(statemod.volumes_from_ki(rows, ["a", "b", "c"]), ("2026-11", {"a": 7}))


class BuildTest(unittest.TestCase):
    def test_two_weeks(self):
        # 1주차: 12/15 내보내기 모양 → 비교 없음
        p1, d1, s1, w1 = buildmod.build(fx("gt_prev_sample.json"), notes(), raw_dir=FX, pool=pool())
        self.assertTrue(d1["compare"]["first"])
        self.assertIn("첫 주 · 지난주와 비교 없음", p1)
        back = statemod.extract(p1)
        self.assertEqual(back, json.loads(json.dumps(s1)))
        self.assertEqual(len(back["weeks"]), 1)
        self.assertIn(["노바", "nova", "meta nova"], back["aliases"])

        # 2주차: 되읽은 기록으로 → 지난주 대비
        n2 = notes()
        n2["issues"].append({"name": "하늘봇 오류", "gt": ["하늘봇 오류"], "group": "우리", "verdict": "직접"})
        n2["issues"] = [i for i in n2["issues"] if i["name"] != "구름챗 에이전트"]
        p2, d2, s2, w2 = buildmod.build(fx("gt_now_sample.json"), n2, prev_state=back, raw_dir=FX)
        self.assertFalse(d2["compare"]["first"])
        st = {i["name"]: i["status"] for i in d2["issues"]}
        self.assertEqual(st["하늘 ai"], "계속")
        self.assertEqual(st["노바"], "계속")
        self.assertEqual(st["하늘봇 오류"], "새로 뜸")
        self.assertEqual([g["name"] for g in d2["compare"]["gone"]], ["구름챗 에이전트"])
        self.assertEqual(len(statemod.extract(p2)["weeks"]), 2)
        self.assertEqual(d2["pool_size"], 8)  # 풀은 기록에서 이어받음

    def test_numbers_and_notes(self):
        page, d, st, warnings = buildmod.build(fx("gt_now_sample.json"), notes(), raw_dir=FX, pool=pool())
        i = {x["name"]: x for x in d["issues"]}
        h = i["하늘 ai"]
        self.assertEqual((h["bucket"], h["growth"], h["start"]), ("5만+", 1000, "2026-12-14T07:20+09:00"))
        self.assertEqual(h["tf_count"], 5)  # '하늘 사진 명소', '구름챗 요금' 은 빠짐
        self.assertEqual([x["n"] for x in h["tf_days"]], [0, 0, 0, 0, 1, 2, 2])
        self.assertEqual(i["노바"]["merged"], ["노바", "nova", "meta nova"])
        self.assertEqual(i["구름챗 에이전트"]["merged"], ["구름챗 에이전트", "구름챗에이전트"])
        self.assertEqual(d["our_tf_total"], 7)
        self.assertEqual(d["own_link_items"], 2)
        self.assertIn('"하늘 ai"가 12월 14일부터 급상승에 올라 5만+까지', d["lead"])
        self.assertIn("기록 7건 가운데 설치", d["todos"][0]["b"])
        self.assertTrue(any("모르는 자리표시" in w for w in warnings))
        self.assertTrue(any("숫자를 직접 씀" in w and "구름챗" in w for w in warnings))
        self.assertTrue(any("trend_finder 파일" in w for w in warnings))  # 노바 tf 없음
        self.assertIn("<title>하늘 AI 주간 이슈</title>", page)

    def test_no_gt_week(self):
        n = notes()
        n["captured_at"] = "2026-12-23T09:00+09:00"
        page, d, st, w = buildmod.build(None, n, raw_dir=FX, pool=pool(), source="trend_finder_only")
        self.assertEqual(d["week"], ["2026-12-16", "2026-12-23"])
        self.assertFalse(d["issues"][0]["in_gt"])
        self.assertEqual(d["issues"][0]["tf_count"], 5)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, CLI] + list(args), capture_output=True, text=True)

    def test_flow(self):
        with tempfile.TemporaryDirectory() as t:
            r = self.run_cli("select", "--gt", fx("gt_now_sample.json"), "--pool", fx("pool_sample.tsv"),
                             "--out", os.path.join(t, "sel.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = self.run_cli("plan", "--selected", os.path.join(t, "sel.json"), "--out", os.path.join(t, "plan.json"))
            self.assertEqual(r.returncode, 3)
            self.assertTrue(r.stdout.strip().splitlines()[-1].startswith("FAIL 3 판정 대기"))
            r = self.run_cli("build", "--gt", fx("gt_now_sample.json"), "--notes", fx("notes_sample.json"),
                             "--pool", fx("pool_sample.tsv"), "--raw", FX, "--out-dir", t)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = self.run_cli("state-extract", "--page", os.path.join(t, "page.html"), "--out", os.path.join(t, "s.json"))
            self.assertEqual(r.returncode, 0, r.stdout)
            r = self.run_cli("diff", "--current", os.path.join(t, "sel.json"), "--state", os.path.join(t, "s.json"),
                             "--out", os.path.join(t, "d.json"))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue(readj(os.path.join(t, "d.json"))["first"])  # 같은 주 기록은 비교 기준이 아님

    def test_extract_missing_page(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "x.html")
            with open(p, "w") as f:
                f.write("<html></html>")
            r = self.run_cli("state-extract", "--page", p, "--out", os.path.join(t, "s.json"))
            self.assertEqual(r.returncode, 3)
            self.assertTrue(r.stdout.startswith("FAIL 3"))


if __name__ == "__main__":
    unittest.main()
