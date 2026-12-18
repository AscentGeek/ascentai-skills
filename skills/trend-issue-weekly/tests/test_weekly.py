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
        # 이슈당 상한(1)을 넘는 합친 검색어는 '추가 시드 키워드'으로 한도 안에서 조회한다
        extra = [x for x in p["seeds"] if x["seed"] == "nova"][0]
        self.assertEqual(extra["priority"], "추가 시드 키워드")
        self.assertEqual(p["seeds"][-1]["priority"], "추가 시드 키워드")
        self.assertEqual(p["lima_estimate"], 2 * p["calls"])
        self.assertTrue(all(s["call"]["limit"] == 100 and s["call"]["period_days"] == 7 for s in p["seeds"]))
        self.assertEqual(p["seeds"][0]["call"]["skill_desc"]["name"], "lm-trend-issue-weekly")
        self.assertEqual(p["seeds"][0]["priority"], "우리 이슈")
        self.assertTrue(p["pending_judgement"])  # 별빛 콘서트 등 판정 대기

    def test_budget_priority_and_cut(self):
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES,
                            decisions={"keep": ["노바"], "aliases": [["노바", "nova"]], "drop_pending": True})
        settings = {"base_keywords": ["하늘 ai", "ai 비서"], "journey_seed": "ai 비서"}
        full = planmod.plan(sel, RULES, budget=100, settings=settings, pool=pool())
        kinds = [(c["priority"], c["kind"]) for c in full["calls_list"]]
        order = [planmod.PRIORITY.index(k[0]) for k in kinds]
        self.assertEqual(order, sorted(order))
        ki = [c for c in full["others"] if c["kind"] == "keyword_info"][0]
        self.assertEqual(ki["call"]["data_type"], "all")
        self.assertEqual(ki["call"]["keywords"][:2], ["하늘 ai", "ai 비서"])
        self.assertIn("ai 에이전트 사용법", ki["call"]["keywords"])        # 풀 전체의 월 값도 받는다
        self.assertTrue([c for c in full["others"] if c["kind"] == "path_finder"])
        self.assertFalse(full["cut"])
        # 한도 6리마: 우리 이슈 2개 + 함께 볼 만한 1개까지만, 나머지는 잘리고 이유가 남는다
        small = planmod.plan(sel, RULES, budget=6, settings=settings, pool=pool())
        self.assertEqual(small["lima_estimate"], 6)
        self.assertEqual([c["priority"] for c in small["calls_list"]], ["우리 이슈", "우리 이슈", "함께 볼 만한 이슈"])
        cut_kinds = [c["kind"] for c in small["cut"]]
        self.assertIn("keyword_info", cut_kinds)
        self.assertIn("path_finder", cut_kinds)
        self.assertTrue(all("한도 6리마" in c["why"] for c in small["cut"]))
        # 앞뒤 검색 시드 키워드가 없으면 건너뛴 이유를 남긴다
        none = planmod.plan(sel, RULES, settings={}, pool=pool())
        self.assertTrue([x for x in none["skipped"] if x["seed"] == "path_finder"])

    def test_fallback(self):
        p = planmod.plan_fallback(pool(), RULES)
        seeds = [s["seed"] for s in p["seeds"]]
        self.assertEqual(seeds[:2], ["하늘 ai", "하늘봇"])
        self.assertIn("구름챗", seeds)
        self.assertNotIn("하늘 ai 라운지", seeds)  # 세 단어 이상은 이름이 아님
        self.assertNotIn("ai 비서", seeds)        # 카테고리 묶음은 시드 키워드 아님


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
        st = statemod.new_state("하늘 AI", pool=[{"keyword": "</pre><script>x</script>", "group": "우리", "origin": "직접 넣음"}])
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


class V2FeatureTest(unittest.TestCase):
    """2차: 키워드 풀 칸 · 두 층 · 같은 분야 · 빼는 말 · 조용한 주 · 묵은 칸 · 내려받기"""

    def test_contains_words(self):
        cw = selmod.contains_words
        self.assertTrue(cw(["연금", "개혁"], ["연금"]))
        self.assertTrue(cw(["부산", "kcc", "이지스"], ["kcc"]))
        self.assertTrue(cw(["에이닷올"], ["에이닷"]))          # 한글 세 글자 이상은 낱말 앞부분도
        self.assertFalse(cw(["seoul", "airport"], ["irp"]))   # 라틴은 낱말 안에 숨은 것 안 침
        self.assertFalse(cw(["셀트리온"], ["트리"]))
        self.assertFalse(cw(["토스트"], ["토스"]))           # 한글 두 글자는 낱말 전체만

    def test_field_candidates_and_exclude(self):
        now = gtmod.load(fx("gt_now_sample.json"))
        field = {"name": "엔터테인먼트", "gt_categories": [4]}
        s = selmod.select(now, pool(), RULES, field=field)
        c = by_name(s)
        self.assertEqual((c["미스터트롯"]["status"], c["미스터트롯"]["group"], c["미스터트롯"]["tier"]),
                         ("needs_judgement", "같은 분야", "함께 볼 만한"))
        self.assertIn("고객 분야(엔터테인먼트)", c["미스터트롯"]["reasons"][0])
        self.assertEqual(c["하늘 ai"]["tier"], "우리")
        s2 = selmod.select(now, pool(), RULES, field=field, exclude=["티켓"])
        self.assertNotIn("별빛 콘서트", by_name(s2))  # 묶인 검색어 '별빛 티켓' 에 빼는 말
        self.assertIn("빼는 말 '티켓'", [d["why"] for d in s2["dropped"]])
        s3 = selmod.select(now, pool(), RULES, field=field, decisions={"drop_pending": True})
        self.assertFalse([x for x in s3["candidates"] if x["status"] == "needs_judgement"])

    def test_pool_view_origin_and_additions(self):
        n = notes()
        n["pool_add"] = [{"keyword": "노바", "group": "경쟁", "why": "판정으로 남김"}]
        n["exclude"] = [{"word": "사진", "why": "하늘 사진 검색"}]
        page, d, st, w = buildmod.build(fx("gt_now_sample.json"), n, raw_dir=FX, pool=pool())
        pv = d["pool_view"]
        self.assertEqual(pv["size"], 9)
        self.assertEqual({o["origin"]: o["n"] for o in pv["origins"]}, {"직접 넣음": 8, "이슈에서 추가됨": 1})
        items = {x["kw"]: x for g in pv["groups"] for x in g["items"]}
        self.assertEqual(items["노바"]["origin"], "이슈에서 추가됨")
        self.assertIn("하늘 ai", items["하늘 ai"]["hit"])
        self.assertFalse(items["무료 ai"]["hit"])
        self.assertEqual(st["exclude"], [{"word": "사진", "why": "하늘 사진 검색"}])
        self.assertEqual([p["keyword"] for p in st["pool"] if p.get("origin") == "이슈에서 추가됨"], ["노바"])
        # 빼는 말이 이슈 기록 세기에도 적용된다 ('하늘 사진 명소' 는 원래도 안 셈 → 개수 그대로)
        self.assertEqual({i["name"]: i["tier"] for i in d["issues"]}["노바"], "함께 볼 만한")

    def test_quiet_week(self):
        n = notes()
        n["issues"] = []
        n["lead"] = ""
        page, d, st, w = buildmod.build(fx("gt_now_sample.json"), n, raw_dir=FX, pool=pool())
        self.assertTrue(d["quiet"] and d["our_missing"])
        self.assertIn("조용한 주", d["lead"])
        self.assertEqual(st["weeks"][-1]["issues"], [])  # 이슈 없음도 기록
        self.assertTrue(d["pool_view"]["size"])           # 남는 칸(키워드 풀)은 그대로

    def test_tf_only_our_issue_and_tf_list(self):
        n = notes()
        n["issues"] = [{"name": "하늘 기록", "gt": [], "group": "우리", "verdict": "직접",
                        "tf": ["tf_haneul.json", "tf_haneul.json"], "tf_match": ["하늘"]},
                       {"name": "노바", "gt": ["노바"], "group": "경쟁", "verdict": "지켜봄", "tf": None}]
        n["lead"] = ""
        page, d, st, w = buildmod.build(fx("gt_now_sample.json"), n, raw_dir=FX, pool=pool())
        i = {x["name"]: x for x in d["issues"]}
        self.assertFalse(i["하늘 기록"]["in_gt"])
        self.assertEqual(i["하늘 기록"]["tf_total"], 7)  # 같은 파일 두 번 → 한 번만
        self.assertFalse([x for x in w if "trend_finder 파일" in x or "급상승 목록에서 못 찾음" in x])
        self.assertIn("이슈 기록에", d["lead"])

    def _ki(self, t, months):
        rows = [{"keyword": k, "monthly_volume": [{"month": m, "total": v} for m, v in months],
                 "demography": {"m_gender_ratio": 40, "f_gender_ratio": 60, "a30_ratio": 50}} for k in ("하늘 ai", "ai 비서")]
        path = os.path.join(t, "ki_%s.json" % months[-1][0])
        with open(path, "w") as f:
            json.dump(rows, f)
        return path

    def test_carry_and_fresh_sections(self):
        hourly = {"captured_at": "2026-12-15T10:00+09:00", "times": ["2026-12-14T00:00", "2026-12-14T01:00"],
                  "series": {"하늘 ai": [10, 100]}}
        n = notes()
        n.update({"base_keywords": ["하늘 ai", "ai 비서"], "journey_seed": "ai 비서", "demo_keyword": "ai 비서"})
        with tempfile.TemporaryDirectory() as t:
            hp = os.path.join(t, "h.json")
            with open(hp, "w") as f:
                json.dump(hourly, f)
            ki1 = self._ki(t, [("2026-10", 5), ("2026-11", 7)])
            p1, d1, s1, _ = buildmod.build(fx("gt_prev_sample.json"), n, raw_dir=FX, pool=pool(),
                                           ki_path=ki1, ki_asof="2026-12-15")
            # 1주차: 전부 이번 실행에서 받음 → 묵은 표시 없음
            self.assertTrue(all(a["fresh"] for a in d1["asof"].values()), d1["asof"])
            self.assertEqual(d1["asof"]["base"]["month"], "2026-11")
            self.assertEqual(d1["new_volume_month"], {"from": None, "to": "2026-11"})
            self.assertEqual(s1["settings"]["journey_seed"], "ai 비서")   # 다음 실행 plan 이 쓴다
            # 2주차: 아무것도 새로 안 받음 → 월 자료는 받은 날 그대로 옮기고 '새로 받지 않음', 곡선은 옮기지 않음
            carry = statemod.extract_page_data(p1)
            n2 = notes()   # 설정을 안 적어도 기록에서 가져온다
            p2, d2, s2, _ = buildmod.build(fx("gt_now_sample.json"), n2, prev_state=statemod.extract(p1),
                                           raw_dir=FX, carry=carry)
            self.assertNotIn("hourly", d2)
            self.assertEqual(d2["asof"]["base"], {"date": "2026-12-15", "fresh": False, "month": "2026-11"})
            self.assertTrue(d2["asof"]["timeline"]["fresh"])
            names = [x["name"] for x in d2["timeline"]["issues"]]
            self.assertIn("노바", names)
            nova = [x for x in d2["timeline"]["issues"] if x["name"] == "노바"][0]
            self.assertEqual([r["kw"] for r in nova["rows"]], ["노바", "nova", "meta nova"])
            self.assertFalse([r for r in nova["rows"] if r["kw"] == "meta nova"][0]["active"])
            self.assertEqual(s2["settings"]["base_keywords"], ["하늘 ai", "ai 비서"])
            self.assertNotIn("new_volume_month", d2)
            # 3주차: 같은 달을 다시 받음 → 확인한 날은 오늘, 새 달 아님 / 새 달이면 방아쇠
            ki_same = self._ki(t, [("2026-10", 5), ("2026-11", 7)])
            p3, d3, s3, _ = buildmod.build(fx("gt_now_sample.json"), n2, prev_state=s2, raw_dir=FX, ki_path=ki_same,
                                           ki_asof="2026-12-17")
            self.assertEqual(d3["asof"]["base"], {"date": "2026-12-17", "fresh": True, "month": "2026-11"})
            self.assertNotIn("new_volume_month", d3)
            ki_new = self._ki(t, [("2026-11", 7), ("2026-12", 9)])
            p4, d4, s4, _ = buildmod.build(fx("gt_now_sample.json"), n2, prev_state=s3, raw_dir=FX, ki_path=ki_new)
            self.assertEqual(d4["new_volume_month"], {"from": "2026-11", "to": "2026-12"})
            self.assertEqual(s4["last_volume_month"], "2026-12")
        with open(buildmod.TEMPLATE, encoding="utf-8") as f:
            tpl = f.read()
        self.assertIn("이번 실행에서 새로 받지 않음", tpl)
        self.assertIn("언제 떠서 언제 식었나", tpl)

    def test_download(self):
        from wklib import download as dl
        import hashlib, io
        body = json.dumps({"data": [{"keyword": "a"}]}).encode()

        class R(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False
        with tempfile.TemporaryDirectory() as t:
            out = os.path.join(t, "x.json")
            n, warn = dl.download("u", hashlib.sha256(body).hexdigest(), out, expect=1, opener=lambda u, timeout: R(body))
            self.assertEqual((n, warn), (1, ""))
            with self.assertRaises(dl.DownloadError):
                dl.download("u", "0" * 64, os.path.join(t, "y.json"), opener=lambda u, timeout: R(body))
            self.assertFalse(os.path.exists(os.path.join(t, "y.json")))
            empty = b"[]"
            with self.assertRaises(dl.DownloadError):
                dl.download("u", hashlib.sha256(empty).hexdigest(), os.path.join(t, "z.json"), opener=lambda u, timeout: R(empty))

    def test_pool_import_groups(self):
        p = poolmod.load_groups({"우리": ["A", "a"], "지켜보는 것": ["B"]}, RULES["group_map"], brand="x")
        self.assertEqual([(e["keyword"], e["group"], e["origin"]) for e in p], [("A", "우리", "직접 넣음"), ("B", "지켜봄", "직접 넣음")])

    def test_plan_uses_download_url(self):
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES)
        self.assertEqual(planmod.plan(sel, RULES)["seeds"][0]["call"]["response_format"], "download_url")


class V3RunTest(unittest.TestCase):
    """3차: 묵은 칸 새로 받기 · 한도 · 시간별 관심도(헤드리스) · 새 이름 후보 · 지켜볼 목록 · 실행 자료"""

    def gt_with(self, *extra):
        g = gtmod.load(fx("gt_now_sample.json"))
        g = copy.deepcopy(g)
        for kw, vol, rel, cats in extra:
            g["items"].append(gtmod.normalize_item({"keyword": kw, "volume": vol, "growth_pct": 700,
                                                    "start": "2026-12-16T08:30+09:00", "end": "", "active": True,
                                                    "related": rel, "category_ids": cats}))
        g["count"] = len(g["items"])
        return g

    def test_new_name_from_related(self):
        # '노바' 묶음의 묶인 검색어에 있던 '메타' 가 따로 급상승 줄로 오름 (풀에 없음, 분류 기타)
        g = self.gt_with(("메타", 2000, ["메타", "메타 ai"], [11]))
        s = selmod.select(g, pool(), RULES, decisions={"keep": ["노바"]})
        c = by_name(s)
        self.assertIn("메타", c)
        self.assertEqual(c["메타"]["status"], "needs_judgement")
        self.assertTrue(c["메타"].get("new_name"))
        self.assertIn("이슈 '노바'의 묶인 검색어", c["메타"]["reasons"][0])
        # 지난 기록의 묶인 검색어도 근거가 된다
        prior = [{"name": "옛이슈", "merged": ["옛이슈"], "related": ["버드"], "group": "경쟁"}]
        g2 = self.gt_with(("버드", 2000, ["버드", "네이버 버드"], [11]))
        self.assertIn("버드", by_name(selmod.select(g2, pool(), RULES, prior=prior)))
        # 너무 작은 줄 · 한 글자는 올리지 않는다
        g3 = self.gt_with(("메타", 100, ["메타"], [11]))
        self.assertNotIn("메타", by_name(selmod.select(g3, pool(), RULES, decisions={"keep": ["노바"]})))

    def test_watch_list(self):
        n = notes()
        n["watch_add"] = [{"term": "노바", "why": "경쟁 신제품"}, "없는말"]
        with tempfile.TemporaryDirectory() as t:
            for f in os.listdir(FX):
                os.symlink(os.path.join(FX, f), os.path.join(t, f))
            with open(os.path.join(t, planmod.watch_file("없는말")), "w") as f:
                json.dump([{"keyword": "없는말 후기", "topic": None}, {"keyword": "다른 것", "topic": None}], f)
            page, d, st, w = buildmod.build(fx("gt_now_sample.json"), n, raw_dir=t, pool=pool(), watch_add=["하늘봇"])
        rows = {r["term"]: r for r in d["watch"]}
        self.assertEqual(rows["노바"]["gt"]["bucket"], "5만+")
        self.assertIsNone(rows["없는말"]["gt"])
        self.assertEqual(rows["없는말"]["tf_count"], 1)
        self.assertIsNone(rows["하늘봇"]["tf_count"])          # 조회 안 함
        self.assertEqual([x["term"] for x in st["watch"]], ["노바", "없는말", "하늘봇"])
        self.assertTrue(all(x["added"] for x in st["watch"]))
        # 상한
        st2 = statemod.new_state()
        warn = statemod.merge_watch(st2, ["a%d" % i for i in range(12)], cap=10)
        self.assertEqual(len(st2["watch"]), 10)
        self.assertEqual(len(warn), 2)
        statemod.merge_watch(st2, remove=["a0"], today="2026-12-17")
        self.assertEqual(len(st2["watch"]), 10)                 # 뺀 말도 기록에 남는다
        self.assertEqual(len(statemod.active_watch(st2)), 9)
        # plan 은 지켜볼 목록을 '함께 볼 만한' 다음, 월 자료 앞에 조회한다
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES, decisions={"drop_pending": True})
        p = planmod.plan(sel, RULES, budget=100, settings={"journey_seed": "ai 비서"}, pool=pool(), watch=st["watch"])
        pr = [c["priority"] for c in p["calls_list"]]
        self.assertLess(pr.index("지켜볼 목록"), pr.index("원래 있던 수요"))
        self.assertIn("tf_watch_", [c for c in p["calls_list"] if c["priority"] == "지켜볼 목록"][0]["file"])

    def test_seen_section(self):
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES, field={"name": "엔터", "gt_categories": [4]})
        pl = planmod.plan(sel, RULES, budget=4, settings={}, pool=pool())
        page, d, st, w = buildmod.build(fx("gt_now_sample.json"), notes(), raw_dir=FX, pool=pool(), selected=sel, plan_res=pl)
        S = d["seen"]
        self.assertEqual(S["gt_total"], 13)
        self.assertTrue(S["candidates"] and S["dropped"])
        self.assertTrue(S["cut"])
        self.assertEqual(S["budget"], 4)
        self.assertIn("이번 실행이 본 자료", page)
        self.assertIsNone(buildmod.build(fx("gt_now_sample.json"), notes(), raw_dir=FX, pool=pool())[1]["seen"])

    DOM = """<html><body><table><tr><td>x1</td><td>하늘 ai</td><td>노바</td></tr><tr><td>평균</td><td>40</td><td>20</td></tr></table>
<table><tr><th>x</th><th>y1</th><th>y2</th></tr>%s</table></body></html>"""

    def fake_dom(self, n=30):
        rows = []
        t = gtmod.dt.datetime(2026, 12, 30, 20, 0)
        for i in range(n):
            x = t + gtmod.dt.timedelta(hours=i)
            ampm = "오전" if x.hour < 12 else "오후"
            h = x.hour % 12 or 12
            rows.append("<tr><td>\u202a%d월 %d일 %s %d:00\u202c</td><td>%d</td><td>%s</td></tr>" % (
                x.month, x.day, ampm, h, i % 100, "<1" if i == 0 else str(i)))
        return self.DOM % "".join(rows)

    def test_hourly_removed(self):
        # 구글 트렌드 탐색 화면(/explore)은 robots.txt 가 막은 주소라 읽지 않는다. 옛 프롬프트가 불러도 건너뛰기만 한다.
        r = subprocess.run([sys.executable, CLI, "hourly", "--from-plan", "x.json", "--out", "/tmp/none.json"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("robots.txt", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(SKILL, "scripts", "wklib", "hourly.py")))
        code = ""
        for root, _, files in os.walk(os.path.join(SKILL, "scripts")):
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        code += fh.read()
        self.assertNotIn("trends.google.com/trends/explore", code)
        self.assertNotIn("trends.google.com/explore", code)
        p = planmod.plan(selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES), RULES, settings={}, pool=pool())
        self.assertNotIn("hourly_terms", p)

    def test_cli_plan_budget_env_and_ref_candidates(self):
        with tempfile.TemporaryDirectory() as t:
            sel = os.path.join(t, "sel.json")
            r = subprocess.run([sys.executable, CLI, "select", "--gt", fx("gt_now_sample.json"), "--pool", fx("pool_sample.tsv"),
                                "--decisions", os.path.join(t, "dec.json"), "--out", sel], capture_output=True, text=True)
            with open(os.path.join(t, "dec.json"), "w") as f:
                json.dump({"drop_pending": True}, f)
            r = subprocess.run([sys.executable, CLI, "select", "--gt", fx("gt_now_sample.json"), "--pool", fx("pool_sample.tsv"),
                                "--decisions", os.path.join(t, "dec.json"), "--out", sel], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            env = dict(os.environ, LIMA_BUDGET="4")
            r = subprocess.run([sys.executable, CLI, "plan", "--selected", sel, "--pool", fx("pool_sample.tsv"),
                                "--journey-seed", "ai 비서", "--out", os.path.join(t, "plan.json")],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            pl = readj(os.path.join(t, "plan.json"))
            self.assertEqual((pl["budget"], pl["lima_estimate"]), (4, 4))
            self.assertTrue(pl["cut"])
            r = subprocess.run([sys.executable, CLI, "ref-candidates", "--gt", fx("gt_now_sample.json"), "--selected", sel,
                                "--gt-category", "4"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("하늘 ai", r.stdout)       # 같은 이름
            self.assertIn("미스터트롯", r.stdout)    # 분야 분류 상위


class V4RenameWatchTest(unittest.TestCase):
    """4차: 구글이 묶음 대표 이름을 바꿔도 지난 이슈와 잇기 · 지켜볼 말을 select·plan 전에 반영"""

    PRIOR = [{"name": "노바", "merged": ["노바", "nova", "meta nova"], "group": "경쟁", "verdict": "경쟁 출시",
              "bucket": "5만+", "volume": 50000, "active": True}]

    def renamed_gt(self):
        g = copy.deepcopy(gtmod.load(fx("gt_now_sample.json")))
        g["items"] = [it for it in g["items"] if it["keyword"] not in ("노바", "nova", "meta nova")]
        g["items"].append(gtmod.normalize_item({"keyword": "폴스타", "volume": 20000, "growth_pct": 300,
                                                "start": "2026-12-16T09:00+09:00", "end": "", "active": True,
                                                "related": ["폴스타", "노바 ai", "메타노바", "ai 에이전트"], "category_ids": [11]}))
        g["count"] = len(g["items"])
        return g

    def test_select_keeps_prior_name(self):
        s = selmod.select(self.renamed_gt(), pool(), RULES, prior=self.PRIOR,
                          aliases=[["노바", "nova", "meta nova"]])
        c = by_name(s)
        self.assertNotIn("폴스타", c)
        n = c["노바"]
        self.assertEqual((n["status"], n["group"], n["google_name"]), ("keep", "경쟁", "폴스타"))
        self.assertEqual(n["merged"], ["폴스타"])
        self.assertEqual(n["seed_terms"], ["노바 ai", "노바"])
        self.assertTrue(any("구글 묶음 이름은 '폴스타'" in r for r in n["reasons"]))
        # plan: 묶인 검색어·이슈 이름으로 조회하고 구글 묶음 이름으로는 조회하지 않는다
        p = planmod.plan(s, RULES, budget=100, settings={}, pool=pool())
        seeds = [x["seed"] for x in p["seeds"] if x["issue"] == "노바"]
        self.assertEqual(seeds[0], "노바 ai")
        self.assertNotIn("폴스타", seeds)
        self.assertTrue([x for x in p["skipped"] if x["seed"] == "폴스타"])
        # diff: 사라짐이 아니라 이어짐
        out, gone = diffmod.compare(self.PRIOR, [dict(n)])
        self.assertEqual(out[0]["status"], "잦아듦")       # 이어졌다(5만+ → 2만+ 라 잦아듦), 사라짐이 아니다
        self.assertEqual(out[0]["prev"]["name"], "노바")
        self.assertFalse(gone)

    def test_diff_links_by_related_when_name_changed(self):
        cur = [{"name": "폴스타", "merged": ["폴스타"], "related": ["뮤즈 ai", "메타뮤즈"], "volume": 50000, "active": True}]
        prev = [{"name": "뮤즈", "merged": ["뮤즈", "muse"], "volume": 50000, "active": True, "bucket": "5만+"}]
        out, gone = diffmod.compare(prev, cur)
        self.assertEqual((out[0]["status"], gone), ("계속", []))
        # 한 글자 이름이나 겹침이 없으면 잇지 않는다
        out, gone = diffmod.compare([{"name": "약", "merged": ["약"]}], [{"name": "x", "merged": ["x"], "related": ["약 효과"]}])
        self.assertEqual(out[0]["status"], "새로 뜸")

    def test_unknown_names_are_not_renamed_to_pool_words(self):
        # '롯데온' 의 묶인 검색어에 경쟁 풀 키워드가 있어도 이름을 바꾸지 않는다 (묶인 검색어로 잇는 것은 지난 이슈·별칭만)
        g = copy.deepcopy(gtmod.load(fx("gt_now_sample.json")))
        g["items"].append(gtmod.normalize_item({"keyword": "롯데온", "volume": 5000, "start": "2026-12-10T15:30+09:00",
                                                "end": "", "related": ["롯데온", "구름챗"], "category_ids": [16]}))
        c = by_name(selmod.select(g, pool(), RULES))
        self.assertIn("롯데온", c)
        self.assertNotIn("google_name", c["롯데온"])

    def test_build_shows_google_name(self):
        n = notes()
        n["issues"] = [{"name": "노바", "gt": ["폴스타"], "group": "경쟁", "verdict": "경쟁 출시", "tf": None}]
        with tempfile.TemporaryDirectory() as t:
            gp = os.path.join(t, "gt.json")
            g = self.renamed_gt()
            with open(gp, "w") as f:
                json.dump({"captured_at": g["captured_at"], "geo": "KR", "count": g["count"],
                           "items": [dict(it, growth_pct=it["growth"]) for it in g["items"]]}, f, ensure_ascii=False)
            st = statemod.new_state(pool=pool())
            statemod.add_week(st, {"start": "2026-12-08", "end": "2026-12-15", "issues": self.PRIOR})
            page, d, st2, w = buildmod.build(gp, n, prev_state=st, raw_dir=FX)
        i = d["issues"][0]
        self.assertEqual((i["name"], i["google_name"], i["status"]), ("노바", "폴스타", "잦아듦"))
        self.assertFalse(d["compare"]["gone"])
        self.assertIn("구글 묶음 이름", page)

    def test_watch_term_becomes_candidate_same_run(self):
        g = copy.deepcopy(gtmod.load(fx("gt_now_sample.json")))
        g["items"].append(gtmod.normalize_item({"keyword": "네이버 버드", "volume": 2000, "growth_pct": 700,
                                                "start": "2026-12-16T08:30+09:00", "end": "", "related": ["네이버 버드", "버드"],
                                                "category_ids": [11]}))
        s0 = selmod.select(g, pool(), RULES)
        self.assertNotIn("네이버 버드", by_name(s0))
        s = selmod.select(g, pool(), RULES, watch=["네이버 버드"])
        c = by_name(s)["네이버 버드"]
        self.assertEqual((c["status"], c["level"], c["group"]), ("keep", 3, "지켜봄"))
        self.assertIn("지켜볼 목록의 말", c["reasons"][0])
        p = planmod.plan(s, RULES, budget=100, settings={}, pool=pool(), watch=[{"term": "네이버 버드"}])
        rows = [x for x in p["calls_list"] if x["seed"] == "네이버 버드"]
        self.assertEqual(len(rows), 1)                       # 이슈 시드 키워드로 한 번만
        self.assertEqual(rows[0]["priority"], "함께 볼 만한 이슈")

    def test_cli_watch_env_reaches_select_and_plan(self):
        with tempfile.TemporaryDirectory() as t:
            g = copy.deepcopy(readj(fx("gt_now_sample.json")))
            g["items"].append({"keyword": "네이버 버드", "geo": "KR", "start": "2026-12-16T08:30+09:00", "end": "", "active": True,
                               "volume": 2000, "bucket": "2000+", "growth_pct": 700, "related": ["네이버 버드", "버드"],
                               "category_ids": [11], "news_count": 1})
            gp = os.path.join(t, "gt.json")
            with open(gp, "w") as f:
                json.dump(g, f, ensure_ascii=False)
            env = dict(os.environ, WATCH_ADD="네이버 버드")
            sel = os.path.join(t, "sel.json")
            r = subprocess.run([sys.executable, CLI, "select", "--gt", gp, "--pool", fx("pool_sample.tsv"), "--out", sel],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("네이버 버드", [c["name"] for c in readj(sel)["candidates"] if c["status"] == "keep"])
            r = subprocess.run([sys.executable, CLI, "plan", "--selected", sel, "--pool", fx("pool_sample.tsv"), "--allow-pending",
                                "--out", os.path.join(t, "plan.json")], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("네이버 버드", [c["seed"] for c in readj(os.path.join(t, "plan.json"))["seeds"]])


class V5ArchiveTest(unittest.TestCase):
    """5차: 급상승 목록을 하루 한 파일로 쌓고 다시 읽기"""

    def setUp(self):
        from wklib import archive
        self.ar = archive
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def day(self, date, items, cap):
        g = {"captured_at": cap, "geo": "KR", "items": [gtmod.normalize_item(dict(it)) for it in items]}
        g["count"] = len(g["items"])
        return self.ar.write_day(g, self.root, date=date)

    def test_roundtrip_and_index(self):
        now = gtmod.load(fx("gt_now_sample.json"))
        rel, n = self.ar.write_day(now, self.root)
        self.assertEqual((rel, n), ("data/gt/kr/2026-12-16.csv", 13))
        back = self.ar.read_day(os.path.join(self.root, rel))
        a = {i["keyword"]: i for i in now["items"]}
        b = {i["keyword"]: i for i in back["items"]}
        for k in ("노바", "meta nova", "별빛 콘서트"):
            for f in ("start", "end", "active", "volume", "bucket", "growth", "related", "category_ids"):
                self.assertEqual(a[k][f], b[k][f], (k, f))
        self.assertEqual(back["captured_at"], now["captured_at"])
        prev = gtmod.load(fx("gt_prev_sample.json"))        # 내보내기 모양: 평소 대비 없음
        self.ar.write_day(prev, self.root, geo="kr")
        self.assertIsNone(self.ar.read_day(os.path.join(self.root, "data/gt/kr/2026-12-15.csv"))["items"][0]["growth"])
        idx = self.ar.scan(self.root)
        self.assertEqual([(e["date"], e["rows"]) for e in idx], [("2026-12-15", 11), ("2026-12-16", 13)])
        merged = self.ar.merge_index([{"date": "2026-12-01", "geo": "kr", "rows": 5, "path": "data/gt/kr/2026-12-01.csv"},
                                      {"date": "2026-12-16", "geo": "kr", "rows": 1, "path": "x"}], idx)
        self.assertEqual([(e["date"], e["rows"]) for e in merged], [("2026-12-01", 5), ("2026-12-15", 11), ("2026-12-16", 13)])
        self.assertEqual(self.ar.wanted(merged, "kr", "2026-12-16", days=35),
                         ["data/gt/kr/2026-12-01.csv", "data/gt/kr/2026-12-15.csv"])
        # 같은 날 재실행은 덮어씀
        self.ar.write_day(dict(now, items=now["items"][:2], count=2), self.root)
        self.assertEqual(self.ar.scan(self.root)[-1]["rows"], 2)

    def test_geo_detection(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "gt_jp_168h_20261216-1537.json")
            with open(p, "w") as f:
                json.dump({"captured_at": "2026-12-16T15:37+09:00", "items": [{"keyword": "a", "volume": 100}]}, f)
            self.assertEqual(gtmod.load(p)["geo"], "JP")
        with self.assertRaises(ValueError):
            self.ar.write_day({"captured_at": "2026-12-16", "geo": "", "items": []}, self.root)

    def test_history_pushed_vs_dropped(self):
        row = lambda kw, start, vol, end="": {"keyword": kw, "start": start, "end": end, "active": not end, "volume": vol,
                                              "related": [], "category_ids": [11]}
        self.day("2026-12-15", [row("노바", "2026-12-09T07:30+09:00", 50000), row("노바 ai", "2026-12-14T09:00+09:00", 1000)],
                 "2026-12-15T18:00+09:00")
        days = self.ar.load_days(self.root, "kr")
        cur = {"items": [gtmod.normalize_item(row("nova", "2026-12-15T10:00+09:00", 5000))]}
        h = self.ar.history_for({"노바", "nova", "노바ai"}, days, cur, "2026-12-16T15:37+09:00")
        self.assertEqual((h["peak"]["kw"], h["peak"]["bucket"], h["peak"]["in_current"]), ("노바", "5만+", False))
        why = {g["kw"]: g["why"] for g in h["gone"]}
        self.assertEqual(why["노바"], "창에서 밀려남")      # 12/09 07:30 < 창 시작 12/09 15:37
        self.assertEqual(why["노바 ai"], "목록에서 빠짐")   # 창 안에서 시작했는데 없어짐

    def test_build_fixes_fade_from_window(self):
        prior = [{"name": "노바", "merged": ["노바", "nova"], "group": "경쟁", "verdict": "경쟁 출시",
                  "bucket": "5만+", "volume": 50000, "active": True}]
        old = copy.deepcopy(readj(fx("gt_now_sample.json")))
        for it in old["items"]:
            if it["keyword"] == "노바":
                it["start"] = "2026-12-09T07:30+09:00"      # 12/16 창 시작(12/09 15:37)보다 앞
        self.day("2026-12-15", old["items"], "2026-12-15T18:00+09:00")
        cur = copy.deepcopy(readj(fx("gt_now_sample.json")))
        cur["items"] = [it for it in cur["items"] if it["keyword"] != "노바"]
        gp = os.path.join(self.root, "cur.json")
        with open(gp, "w") as f:
            json.dump(cur, f, ensure_ascii=False)
        st = statemod.new_state(pool=pool())
        statemod.add_week(st, {"start": "2026-12-08", "end": "2026-12-15", "issues": prior})
        n = notes()
        n["issues"] = [{"name": "노바", "gt": ["nova", "meta nova"], "group": "경쟁", "verdict": "경쟁 출시", "tf": None}]
        # 쌓인 자료 없이: 2만+ < 5만+ → 잦아듦 (오판)
        _, d0, _, _ = buildmod.build(gp, n, prev_state=st, raw_dir=FX)
        self.assertEqual(d0["issues"][0]["status"], "잦아듦")
        # 쌓인 자료로: 큰 줄이 창에서 밀려난 것 → 계속 + 설명, 최고 구간은 5만+
        page, d, st2, _ = buildmod.build(gp, n, prev_state=st, raw_dir=FX, archive_dir=self.root)
        i = d["issues"][0]
        self.assertEqual(i["status"], "계속")
        self.assertIn("7일 창에서 밀려나", i["status_note"])
        self.assertEqual(i["history"]["peak"]["bucket"], "5만+")
        self.assertEqual([e["date"] for e in st2["archive"]], ["2026-12-15"])
        self.assertIn("쌓인 자료", page)
        self.assertEqual(statemod.extract(page)["archive"], st2["archive"])

    def test_gone_issue_marked_window(self):
        prior = [{"name": "옛이슈", "merged": ["옛이슈"], "group": "경쟁", "bucket": "1만+", "volume": 10000, "active": False}]
        self.day("2026-12-15", [{"keyword": "옛이슈", "start": "2026-12-08T10:00+09:00", "end": "2026-12-08T20:00+09:00",
                                  "active": False, "volume": 10000, "related": [], "category_ids": []}], "2026-12-15T09:00+09:00")
        st = statemod.new_state(pool=pool())
        statemod.add_week(st, {"start": "2026-12-08", "end": "2026-12-15", "issues": prior})
        _, d, _, _ = buildmod.build(fx("gt_now_sample.json"), notes(), prev_state=st, raw_dir=FX, archive_dir=self.root)
        g = [x for x in d["compare"]["gone"] if x["name"] == "옛이슈"][0]
        self.assertIn("7일 창에서 밀려남", g["why"])

    def test_period_and_coverage(self):
        row = lambda kw, start, vol, end="": {"keyword": kw, "start": start, "end": end, "active": not end, "volume": vol,
                                              "related": [kw], "category_ids": [11]}
        self.day("2026-12-15", [row("a", "2026-12-14T10:00+09:00", 1000), row("b", "2026-12-09T10:00+09:00", 500)],
                 "2026-12-15T09:00+09:00")
        self.day("2026-12-16", [row("a", "2026-12-14T10:00+09:00", 5000, "2026-12-15T20:00+09:00"),
                                row("c", "2026-12-16T01:00+09:00", 200)], "2026-12-16T09:00+09:00")
        p = self.ar.period(self.ar.load_days(self.root, "kr"), "2026-12-14", "2026-12-16")
        a = {i["keyword"]: i for i in p["items"]}
        self.assertEqual(sorted(a), ["a", "c"])
        self.assertEqual((a["a"]["volume"], a["a"]["end"], a["a"]["first_seen"], a["a"]["last_seen"]),
                         (5000, "2026-12-15T20:00+09:00", "2026-12-15", "2026-12-16"))
        self.assertEqual(p["uncovered"], [])
        self.assertEqual(self.ar.coverage_gaps(["2026-12-15"], "2026-12-01", "2026-12-09"),
                         ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-05", "2026-12-06", "2026-12-07"])

    def test_cli_archive_flow(self):
        r = subprocess.run([sys.executable, CLI, "archive-add", "--gt", fx("gt_now_sample.json"), "--gt", fx("gt_prev_sample.json"),
                            "--root", self.root], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        st = statemod.new_state()
        st["archive"] = self.ar.scan(self.root)
        sp = os.path.join(self.root, "state.json")
        with open(sp, "w") as f:
            json.dump(st, f)
        r = subprocess.run([sys.executable, CLI, "archive-list", "--state", sp, "--geo", "kr", "--before", "2026-12-17"],
                           capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout), ["data/gt/kr/2026-12-15.csv", "data/gt/kr/2026-12-16.csv"])
        # Artifact read 가 다른 폴더에 저장한 것을 작업 폴더로 모은다 (이미 있는 오늘 파일은 덮지 않음)
        src = os.path.join(self.root, "readback", "abc")
        os.makedirs(os.path.join(src, "data/gt/kr"))
        with open(os.path.join(src, "data/gt/kr/2026-12-01.csv"), "w") as f:
            f.write(",".join(self.ar.COLUMNS) + "\n")
        dst = os.path.join(self.root, "site")
        r = subprocess.run([sys.executable, CLI, "archive-collect", "--src", os.path.join(self.root, "readback"), "--root", dst],
                           capture_output=True, text=True)
        self.assertTrue(os.path.exists(os.path.join(dst, "data/gt/kr/2026-12-01.csv")), r.stdout + r.stderr)
        r = subprocess.run([sys.executable, CLI, "archive-period", "--root", self.root, "--geo", "kr", "--last-week",
                            "--today", "2026-12-17", "--out", os.path.join(self.root, "lw.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lw = readj(os.path.join(self.root, "lw.json"))
        self.assertEqual(lw["period"], ["2026-12-07", "2026-12-13"])
        self.assertIn("noVa".lower(), [i["keyword"] for i in lw["items"]])   # 12/10 시작 nova
        self.assertEqual(gtmod.load(os.path.join(self.root, "lw.json"))["count"], lw["count"])   # select 에 그대로 넣을 수 있다


@unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
class V6DownloadsTest(unittest.TestCase):
    """6차: 쌓인 자료 내려받기를 아티팩트 downloads 기능으로 (일반 링크는 아티팩트 화면이 막는다)"""

    @classmethod
    def setUpClass(cls):
        from wklib import archive
        cls.tmp = tempfile.TemporaryDirectory()
        root = cls.tmp.name
        archive.write_day(gtmod.load(fx("gt_now_sample.json")), root)
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES)
        pl = planmod.plan(sel, RULES, budget=4, settings={}, pool=pool())
        page, d, st, w = buildmod.build(fx("gt_now_sample.json"), notes(), raw_dir=FX, pool=pool(), archive_dir=root,
                                        selected=sel, plan_res=pl)
        cls.page = os.path.join(root, "page.html")
        with open(cls.page, "w", encoding="utf-8") as f:
            f.write(page)
        cls.html = page

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_js(self, mode):
        r = subprocess.run(["node", os.path.join(HERE, "downloads_check.js"), self.page, mode], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout.strip().splitlines()[-1])

    def test_page_has_buttons_not_links(self):
        self.assertIn('data-dl-path="${esc(e.path)}"', self.html)
        self.assertNotIn('href="${esc(e.path)}" download', self.html)
        self.assertIn('claude.use("downloads")', self.html)
        self.assertNotIn("claude.downloads", self.html.replace('claude.use("downloads")', ""))

    def test_save_with_bom(self):
        o = self.run_js("ok")
        self.assertEqual((o["dl"], o["fileDisabled"], o["fileHidden"]), ("object", False, False))
        names = [x["filename"] for x in o["saved"]]
        self.assertEqual(names, ["gt_kr_2026-12-17.csv", "seen_2026-12-16.csv"])
        self.assertTrue(all(x["isBlob"] and x["bom"] for x in o["saved"]))
        self.assertTrue(o["saved"][0]["text"].startswith("\ufeffkeyword,start"))
        seen = o["saved"][1]["text"]
        self.assertTrue(seen.startswith("\ufeff구분,검색어,결과"))
        self.assertIn("후보,하늘 ai,남김", seen)
        self.assertIn("잘림,", seen)
        self.assertEqual(o["csvQuote"], '"a,b","x""y",plain\n')

    def test_null_hides_buttons(self):
        o = self.run_js("null")
        self.assertEqual((o["dl"], o["fileHidden"]), ("null", True))
        self.assertIn("이 화면에서는 내려받을 수 없어요.", o["msgs"])

    def test_declined_and_rate_limited(self):
        o = self.run_js("declined")
        self.assertEqual(o["saved"], [])
        self.assertIn("저장하지 않았어요.", o["msgs"])
        self.assertEqual(o["fileHidden"], False)        # 거절은 기능을 끄지 않는다 (다시 누르면 다시 묻는다, 자동 재시도 없음)
        o = self.run_js("rate")
        self.assertIn("잠시 뒤에 다시 눌러 주세요.", o["msgs"])


class V7GoogleTrendsTermsTest(unittest.TestCase):
    """7차: 구글 트렌드 이용 조건 — 자동으로 읽는 주소는 /trending 뿐, 재사용 때 출처 표시"""

    def test_only_trending_is_fetched(self):
        with open(os.path.join(SKILL, "scripts", "wklib", "gt.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("https://trends.google.com/trending?", src)
        self.assertNotIn("/explore", src)
        with open(os.path.join(SKILL, "RUNBOOK.md"), encoding="utf-8") as f:
            rb = f.read()
        self.assertIn("자동으로 읽는 구글 트렌드 주소는 `/trending` 뿐", rb)
        self.assertNotIn("$W hourly", rb)
        self.assertNotIn("| `HOURLY`", rb)             # 입력 표에서 뺐다
        self.assertIn("실행당 나라마다 한 번만 읽고, 실패해도 다시 시도하지 않는다", rb)

    def test_page_attributes_google_trends(self):
        from wklib import archive
        with tempfile.TemporaryDirectory() as t:
            archive.write_day(gtmod.load(fx("gt_now_sample.json")), t)
            page, d, st, w = buildmod.build(fx("gt_now_sample.json"), notes(), raw_dir=FX, pool=pool(), archive_dir=t,
                                            ref_paths={"jp": fx("gt_now_sample.json")})
        self.assertNotIn("hourly", d)
        self.assertTrue(d["timeline"]["issues"])          # 항상 시작·끝 막대
        for needle in ("자료: Google 트렌드 — 급상승 목록", "급상승 목록 파일 — 자료: Google 트렌드",
                       '<p class="src">자료: Google 트렌드</p>', "${GT_SRC}"):
            self.assertIn(needle, page)
        # 구글 트렌드 출처 문장에 광고·월 검색량 자료를 같이 묶지 않는다
        src_line = [l for l in page.splitlines() if "자료: Google 트렌드 — " in l][0]
        for word in ("광고", "월 검색량", "리스닝마인드", "keyword_info"):
            self.assertNotIn(word, src_line)


class V8DailyTest(unittest.TestCase):
    """8차: 매일 브리핑 — 세 칸, 어제 대비, 오늘 한 줄"""

    def setUp(self):
        from wklib import archive
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        archive.write_day(gtmod.load(fx("gt_prev_sample.json")), self.root, geo="kr")   # 어제 = 12/15
        archive.write_day(gtmod.load(fx("gt_now_sample.json")), self.root)              # 오늘 = 12/16

    def tearDown(self):
        self.tmp.cleanup()

    def daily_notes(self):
        n = notes()
        n["issues"] = [
            {"name": "하늘 ai", "gt": ["하늘 ai"], "group": "우리", "verdict": "직접", "tf": "tf_haneul.json", "tf_match": ["하늘"],
             "line": "우리 서비스 이름이 급상승에 올랐어요."},
            {"name": "구름챗 에이전트", "gt": ["구름챗 에이전트", "구름챗에이전트"], "group": "경쟁", "verdict": "경쟁 출시", "tf": None,
             "line": "경쟁 서비스의 새 기능이라 비교 글이 늘 수 있어요."},
            {"name": "노바", "gt": ["노바", "nova", "meta nova"], "group": "같은 분야", "verdict": "지켜봄", "tf": None, "line": "같은 분야"},
            {"name": "하늘봇 오류", "gt": ["하늘봇 오류"], "group": "카테고리", "verdict": "지켜봄", "tf": None, "line": "오늘 새로 뜸"},
        ]
        return n

    def build(self, n, **kw):
        return buildmod.build(fx("gt_now_sample.json"), n, raw_dir=FX, pool=pool(), archive_dir=self.root, mode="daily", **kw)

    def test_tiers_and_day_over_day(self):
        page, d, st, w = self.build(self.daily_notes())
        self.assertEqual((d["mode"], d["date"], d["yesterday"]), ("daily", "2026-12-16", "2026-12-15"))
        i = {x["name"]: x for x in d["issues"]}
        self.assertEqual({k: v["tier_daily"] for k, v in i.items()},
                         {"하늘 ai": "직접", "구름챗 에이전트": "살펴볼", "노바": "카테고리", "하늘봇 오류": "카테고리"})
        self.assertEqual(i["하늘 ai"]["dod"]["status"], "이어짐")         # 5만+ → 5만+
        self.assertEqual(i["구름챗 에이전트"]["dod"]["status"], "커짐")   # 1천+ → 2천+
        self.assertEqual(i["구름챗 에이전트"]["dod"]["prev_bucket"], "1천+")
        self.assertEqual(i["노바"]["dod"]["status"], "커짐")              # 2만+ → 5만+
        self.assertEqual(i["하늘봇 오류"]["dod"]["status"], "새로 뜸")
        self.assertTrue(d["headline"].startswith("오늘 하늘 AI·제품과 직접 걸린 이슈가 1건 있어요"))

    def test_day_over_day_down_and_pushed(self):
        from wklib import daily
        cap = "2026-12-16T15:37+09:00"
        mk = lambda kw, start, vol, end="": gtmod.normalize_item({"keyword": kw, "start": start, "end": end, "volume": vol,
                                                                  "related": [], "category_ids": []})
        y = {"items": [mk("a", "2026-12-14T10:00+09:00", 5000), mk("b", "2026-12-09T08:00+09:00", 50000)]}
        t = {"items": [mk("a", "2026-12-14T10:00+09:00", 2000)]}
        self.assertEqual(daily.day_over_day({"a"}, t, y, cap)["status"], "식음")
        t2 = {"items": [mk("b2", "2026-12-15T10:00+09:00", 5000)]}
        r = daily.day_over_day({"b", "b2"}, t2, y, cap)      # 큰 줄 b 가 7일 범위 밖으로
        self.assertEqual(r["status"], "7일 범위에서 밀려남")
        self.assertIn("7일 범위 밖", r["note"])
        t3 = {"items": [mk("a", "2026-12-14T10:00+09:00", 5000, end="2026-12-15T20:00+09:00")]}
        self.assertEqual(daily.day_over_day({"a"}, t3, y, cap)["status"], "식음")   # 진행 중 → 끝남
        self.assertEqual(daily.day_over_day({"a"}, t, None, cap)["label"], "비교할 어제 기록 없음")

    def test_no_yesterday_and_quiet_headline(self):
        from wklib import archive
        with tempfile.TemporaryDirectory() as t:
            archive.write_day(gtmod.load(fx("gt_now_sample.json")), t)
            n = self.daily_notes()
            n["issues"] = [x for x in n["issues"] if x["group"] != "우리"]
            page, d, st, w = buildmod.build(fx("gt_now_sample.json"), n, raw_dir=FX, pool=pool(), archive_dir=t, mode="daily")
        self.assertIsNone(d["yesterday"])
        self.assertTrue(all(x["dod"]["label"] == "비교할 어제 기록 없음" for x in d["issues"]))
        self.assertTrue(d["headline"].startswith("오늘은 하늘 AI·제품과 직접 걸린 이슈가 없어요."))

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render_daily(self):
        n = self.daily_notes()
        n["watch_add"] = ["노바"]
        page, d, st, w = self.build(n)
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "p.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(page)
            out = subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout
        order = [out.index(x) for x in ("오늘의 이슈", "오늘 하늘 AI·제품과 직접 걸린", "<h2>우리 브랜드·제품과 직접 관련된 이슈 1건",
                                         "<h2>카테고리 이슈 2건", "<h2>직접 관련은 없지만 살펴볼 만한 것 1건", "<h2>지켜보는 키워드")]
        self.assertEqual(order, sorted(order))
        self.assertIn("어제(12월 15일) 대비", out)
        self.assertIn("어제 대비 커짐", out)
        self.assertIn("어제 1천+", out)
        self.assertIn("card direct", out)
        self.assertIn("자료: Google 트렌드", out)
        # 날마다 새로 생긴 검색어: 칸 제목은 쉬운 말, 막대마다 건수(위)와 날짜(아래)가 늘 보인다 (0건인 날도 날짜)
        i0 = next(i for i in d["issues"] if i["tf_days"] and i["tf_count"])
        self.assertIn("날마다 새로 생긴 검색어", out)
        self.assertNotIn("이슈로 센 기록", out)
        self.assertIn("이 이슈에 맞는 %d건" % i0["tf_count"] if i0["tf_total"] > i0["tf_count"] else
                      "이 이슈에 맞는 기록 %d건" % i0["tf_count"], out)
        self.assertIn("자료: 리스닝마인드 이슈 기록", out)
        for x in i0["tf_days"]:
            lab = "%d/%d" % (int(x["d"][5:7]), int(x["d"][8:10]))
            self.assertIn("<span>%s</span>" % lab, out)
            self.assertIn('>%d</b><i class="%s"' % (x["n"], "on" if x["n"] else ""), out)
        self.assertTrue(any(x["n"] == 0 for x in i0["tf_days"]))     # 0건인 날도 날짜가 붙는다
        # 직접 관련이 없으면 '오늘은 없음' 을 접어서
        n2 = self.daily_notes()
        n2["issues"] = [x for x in n2["issues"] if x["group"] != "우리"]
        page2 = self.build(n2)[0]
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "p.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(page2)
            out2 = subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout
        self.assertIn("우리 브랜드·제품과 직접 관련된 이슈 · 오늘은 없음", out2)
        self.assertIn('details class="none"', out2)


class V9LightDailyTest(unittest.TestCase):
    """9차: 가볍게 돌기 — 달라진 것만 조회, 매일 기록 파일, 월 자료는 매일 안 받음"""

    def setUp(self):
        from wklib import archive
        self.ar = archive
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def notes_for(self, tf_haneul):
        n = notes()
        n["issues"] = [
            {"name": "하늘 ai", "gt": ["하늘 ai"], "group": "우리", "verdict": "직접", "tf": tf_haneul, "tf_match": ["하늘 ai", "하늘봇"]},
            {"name": "노바", "gt": ["노바", "nova", "meta nova"], "group": "경쟁", "verdict": "경쟁 출시", "tf": None},
        ]
        return n

    def test_two_days(self):
        # 1일차(12/15): 처음 실행 → 매일 기록 파일이 생기고 이슈 기록이 담긴다
        self.ar.write_day(gtmod.load(fx("gt_prev_sample.json")), self.root, geo="kr")
        p1, d1, s1, _ = buildmod.build(fx("gt_prev_sample.json"), self.notes_for("tf_haneul.json"), raw_dir=FX, pool=pool(),
                                       archive_dir=self.root, mode="daily")
        rec_path = os.path.join(self.root, "data/daily/2026-12-15.json")
        self.assertTrue(os.path.exists(rec_path))
        rec = readj(rec_path)
        r = {x["name"]: x for x in rec["issues"]}
        self.assertEqual(r["하늘 ai"]["tier"], "직접")
        self.assertEqual(r["하늘 ai"]["tf"]["tf_count"], 5)
        self.assertEqual(r["하늘 ai"]["tf_checked"], "2026-12-15")
        self.assertEqual(r["하늘 ai"]["dod"]["label"], "비교할 어제 기록 없음")
        self.assertEqual([e["date"] for e in s1["daily"]], ["2026-12-15"])
        # 2일차(12/16) plan: 하늘 ai 는 5만+ 그대로 → 어제 기록을 옮기고 조회하지 않음, 노바는 2만+→5만+ 커짐 → 조회
        self.ar.write_day(gtmod.load(fx("gt_now_sample.json")), self.root)
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES,
                            decisions={"keep": ["노바"], "aliases": [["노바", "nova"]], "drop_pending": True})
        days = self.ar.load_days(self.root, "kr")
        pl = planmod.plan(sel, RULES, settings={"journey_seed": "ai 비서", "base_keywords": ["하늘 ai"]}, pool=pool(),
                          mode="daily", yday_record=rec, yday_gt=days["2026-12-15"])
        self.assertEqual([x["issue"] for x in pl["reuse"]], ["하늘 ai"])
        seeds = [x["seed"] for x in pl["seeds"]]
        self.assertNotIn("하늘 ai", seeds)
        self.assertIn("노바", seeds)
        self.assertFalse([c for c in pl["calls_list"] if c["kind"] in ("keyword_info", "path_finder") and c["priority"] != "원래 있던 수요"])
        self.assertTrue([x for x in pl["skipped"] if x["seed"] == "path_finder" and "매일" in x["why"]])
        # 2일차 build: 하늘 ai 이슈 기록 파일이 없어도 어제 기록을 '어제 확인'으로 옮긴다
        p2, d2, s2, w2 = buildmod.build(fx("gt_now_sample.json"), self.notes_for("tf_none_today.json"), raw_dir=FX, pool=pool(),
                                        archive_dir=self.root, mode="daily", yday_record=rec, plan_res=pl)
        h = {x["name"]: x for x in d2["issues"]}["하늘 ai"]
        self.assertTrue(h["tf_reused"])
        self.assertEqual((h["tf_count"], h["tf_checked"]), (5, "2026-12-15"))
        self.assertEqual(h["dod"]["status"], "이어짐")
        self.assertFalse([x for x in w2 if "trend_finder 파일" in x and "하늘 ai" in x])
        rec2 = readj(os.path.join(self.root, "data/daily/2026-12-16.json"))
        self.assertEqual(rec2["yesterday"], "2026-12-15")
        self.assertEqual({x["name"]: x["tf_checked"] for x in rec2["issues"]}["하늘 ai"], "2026-12-15")   # 다시 조회 안 함
        self.assertEqual(rec2["lima"], pl["lima_estimate"])
        self.assertEqual([e["date"] for e in s2["daily"]], ["2026-12-15", "2026-12-16"])

    def test_quiet_day_lima_and_new_names(self):
        rec = {"date": "2026-12-15", "issues": [
            {"name": "하늘 ai", "merged": ["하늘 ai"], "tf": {"tf_count": 5}, "tf_checked": "2026-12-15"},
            {"name": "구름챗 에이전트", "merged": ["구름챗 에이전트", "구름챗에이전트"], "tf": {"tf_count": 1}},
            {"name": "노바", "merged": ["노바", "nova", "meta nova"], "tf": {"tf_count": 2}},
            {"name": "피망", "merged": ["피망"], "tf": {"tf_count": 0}},
            {"name": "별빛 콘서트", "merged": ["별빛 콘서트"], "tf": {"tf_count": 0}},
            {"name": "하늘봇 오류", "merged": ["하늘봇 오류"], "tf": {"tf_count": 0}}]}
        now = gtmod.load(fx("gt_now_sample.json"))
        sel = selmod.select(now, pool(), RULES, decisions={"keep": ["노바", "피망", "별빛 콘서트"], "aliases": [["노바", "nova"]],
                                                           "drop_pending": True})
        # 조용한 날: 어제와 오늘 목록이 같다 → 조회 0회
        quiet = planmod.plan(sel, RULES, settings={"journey_seed": "ai 비서"}, pool=pool(), mode="daily", yday_record=rec, yday_gt=now)
        self.assertEqual(quiet["lima_estimate"], 0)
        self.assertLessEqual(quiet["lima_estimate"], quiet["quiet_target"])
        # 이슈 있는 날: 어제 목록(12/15)과 비교 → 새로 뜸·커짐만 조회, 새 이름(풀·어제 기록에 없음)이면 그 이름만 월 검색량
        rec2 = dict(rec, issues=[x for x in rec["issues"] if x["name"] != "하늘봇 오류"])
        busy = planmod.plan(sel, RULES, settings={"journey_seed": "ai 비서"}, pool=pool(), mode="daily", yday_record=rec2,
                            yday_gt=gtmod.load(fx("gt_prev_sample.json")))
        kinds = [(c["kind"], c["seed"]) for c in busy["calls_list"]]
        self.assertIn(("trend_finder", "하늘봇 오류"), kinds)
        ki = [c for c in busy["calls_list"] if c["kind"] == "keyword_info"]
        self.assertEqual(len(ki), 1)
        self.assertEqual(ki[0]["call"]["keywords"], ["하늘봇 오류"])
        self.assertFalse([c for c in busy["calls_list"] if c["kind"] == "path_finder"])
        self.assertGreater(busy["lima_estimate"], quiet["lima_estimate"])
        # 주간(weekly) plan 은 예전처럼 월 자료를 받는다
        wk = planmod.plan(sel, RULES, budget=100, settings={"journey_seed": "ai 비서"}, pool=pool())
        self.assertTrue([c for c in wk["calls_list"] if c["kind"] == "path_finder"])

    def test_daily_watch_not_queried_without_row(self):
        sel = selmod.select(gtmod.load(fx("gt_now_sample.json")), pool(), RULES, decisions={"drop_pending": True})
        p = planmod.plan(sel, RULES, settings={}, pool=pool(), watch=[{"term": "없는말"}], mode="daily", yday_record={"issues": []},
                         yday_gt=None)
        self.assertFalse([c for c in p["calls_list"] if c["seed"] == "없는말"])
        self.assertTrue([x for x in p["skipped"] if x["seed"] == "없는말"])


class V10WatchRemoveTest(unittest.TestCase):
    """10차: 지켜볼 목록 넣고 빼기 — 뺀 날만 남기고 지우지 않는다"""

    def test_merge_watch_remove_and_readd(self):
        st = statemod.new_state()
        statemod.merge_watch(st, ["네이버 버드", "에이닷"], today="2026-12-15")
        statemod.merge_watch(st, remove=["에이닷"], today="2026-12-17")
        e = {w["term"]: w for w in st["watch"]}
        self.assertEqual((e["에이닷"]["added"], e["에이닷"]["removed"]), ("2026-12-15", "2026-12-17"))
        self.assertEqual([w["term"] for w in statemod.active_watch(st)], ["네이버 버드"])
        statemod.merge_watch(st, ["에이닷"], today="2026-12-20")       # 다시 넣기
        e = {w["term"]: w for w in st["watch"]}
        self.assertNotIn("removed", e["에이닷"])
        self.assertEqual((e["에이닷"]["added"], e["에이닷"]["readded"]), ("2026-12-15", "2026-12-20"))
        # 같은 실행에서 넣고 빼면 빼기가 이긴다
        statemod.merge_watch(st, ["x"], ["x"], today="2026-12-21")
        self.assertNotIn("x", [w["term"] for w in statemod.active_watch(st)])

    def test_build_and_cli(self):
        n = notes()
        st = statemod.new_state(pool=pool())
        statemod.merge_watch(st, ["노바", "없는말"], today="2026-12-15")
        page, d, st2, w = buildmod.build(fx("gt_now_sample.json"), n, prev_state=st, raw_dir=FX, mode="daily",
                                         watch_remove=["없는말"])
        self.assertEqual([x["term"] for x in d["watch"]], ["노바"])
        self.assertEqual(d["watch_removed"][0]["term"], "없는말")
        self.assertTrue(d["watch_removed"][0]["removed"])
        self.assertEqual(statemod.extract(page)["watch"], st2["watch"])
        # select·plan 도 WATCH_REMOVE 를 읽어 뺀 말은 맞춰 보지 않는다
        with tempfile.TemporaryDirectory() as t:
            sp_ = os.path.join(t, "state.json")
            with open(sp_, "w") as f:
                json.dump(st, f, ensure_ascii=False)
            env = dict(os.environ, WATCH_REMOVE="노바")
            sel = os.path.join(t, "sel.json")
            r = subprocess.run([sys.executable, CLI, "select", "--gt", fx("gt_now_sample.json"), "--state", sp_, "--out", sel],
                               capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            reasons = " ".join(" ".join(c["reasons"]) for c in readj(sel)["candidates"])
            self.assertNotIn("지켜볼 목록의 말 '노바'", reasons)

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render_removed(self):
        st = statemod.new_state(pool=pool())
        statemod.merge_watch(st, ["노바", "없는말"], today="2026-12-15")
        page = buildmod.build(fx("gt_now_sample.json"), notes(), prev_state=st, raw_dir=FX, mode="daily", watch_remove=["없는말"])[0]
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "p.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(page)
            out = subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout
        self.assertIn("지켜보는 키워드 1개", out)
        self.assertIn("뺀 키워드 1개", out)
        self.assertIn("12월 15일", out)


class V11PeriodTest(unittest.TestCase):
    """11차: 주간·월간 정리 — 매일 기록만 모아서, 모자란 날은 채우지 않고"""

    def setUp(self):
        import shutil
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        shutil.copytree(os.path.join(FX, "daily"), os.path.join(self.root, "data", "daily"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_week_summary(self):
        from wklib import period
        s, e, days = period.period_range("week", "2026-12-17")
        self.assertEqual((s, e, len(days)), ("2026-12-11", "2026-12-17", 7))
        recs = period.load_records(self.root, s, e)
        summ = period.summarize(recs, "week", s, e, days, "하늘 AI")
        self.assertEqual(summ["missing_days"], ["2026-12-14"])
        self.assertEqual(len(summ["record_days"]), 6)
        i = {x["name"]: x for x in summ["issues"]}
        self.assertEqual(set(i), {"하늘 ai", "노바", "피망"})              # 노바·nova 는 하나로
        self.assertEqual((i["하늘 ai"]["tier"], i["하늘 ai"]["days"], i["하늘 ai"]["peak_bucket"]), ("직접", 3, "2만+"))
        self.assertEqual((i["노바"]["days"], i["노바"]["peak_bucket"], i["노바"]["peak_date"]), (5, "5만+", "2026-12-16"))
        self.assertEqual((i["노바"]["first"], i["노바"]["last"], i["노바"]["last_dod"]), ("2026-12-12", "2026-12-17", "7일 범위에서 밀려남"))
        self.assertEqual(summ["counts"], {"직접": 1, "카테고리": 1, "살펴볼": 1})
        self.assertIn('"하늘 ai"(3일)', summ["headline"])
        self.assertIn('"노바"(최고 5만+)', summ["headline"])
        self.assertEqual(summ["lima_total"], 12)
        flow = summ["watch_flow"][0]
        self.assertEqual(flow["term"], "노바")
        self.assertEqual([c["state"] for c in flow["cells"]], ["급상승 없음", "급상승", "급상승", "기록 없음", "급상승", "급상승", "급상승"])

    def test_month_range_and_page(self):
        st = statemod.new_state(brand="하늘 AI", pool=pool())
        statemod.merge_watch(st, ["노바", "에이닷"], today="2026-12-01")
        statemod.merge_watch(st, remove=["에이닷"], today="2026-12-12")
        page, d = buildmod.build_period(self.root, "month", "2026-12-17", prev_state=st)
        P = d["period"]
        self.assertEqual((P["from"], len(P["range_days"]), len(P["record_days"])), ("2026-12-01", 17, 6))
        self.assertEqual([w["term"] for w in P["removed_watch"]], ["에이닷"])
        self.assertIn("<title>하늘 AI 월간 이슈 정리</title>", page)
        self.assertEqual(statemod.extract(page)["watch"], st["watch"])    # 기록은 그대로 싣는다

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render_and_cli(self):
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([sys.executable, CLI, "period", "--period", "week", "--root", self.root, "--end", "2026-12-17",
                                "--brand", "하늘 AI", "--out-dir", t], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("기록 6일치(기간 7일)", r.stdout)
            self.assertIn("기록이 없는 날: 2026-12-14", r.stdout)
            out = subprocess.run(["node", os.path.join(HERE, "render_check.js"), os.path.join(t, "period.html")],
                                 capture_output=True, text=True).stdout
        for needle in ("하늘 AI 주간 이슈 정리", "기록 6일치 (기간 7일 중)", "12월 14일)은 채워 넣지 않았어요",
                       "기간 중 우리 브랜드·제품 이슈 1건", "카테고리에서 가장 컸던 것", "지켜본 키워드의 흐름", "자료: Google 트렌드"):
            self.assertIn(needle, out)
        self.assertIn('class="miss"', out)
        # 날짜별 칸: 칸 아래 날짜 숫자와 늘 보이는 범례 (마우스를 올리지 않아도)
        for needle in ("날마다 브리핑에 있었나", "칸 아래 숫자는 날짜(12월)", "그날 브리핑에 있었음", "그날 기록이 없음",
                       '<span class="strip-days" aria-hidden="true"><span>11</span>', "칸 읽는 법"):
            self.assertIn(needle, out)

    def test_empty_period(self):
        with tempfile.TemporaryDirectory() as t:
            page, d = buildmod.build_period(t, "week", "2026-12-17", brand="하늘 AI")
        self.assertEqual(d["period"]["record_days"], [])
        self.assertEqual(len(d["period"]["missing_days"]), 7)
        self.assertIn("직접 걸린 이슈는 없었어요", d["period"]["headline"])


class V12CategoryFeedTest(unittest.TestCase):
    """12차: 카테고리 칸 — 고객 분야 분류의 그날 급상승을 조회 없이"""

    def setUp(self):
        from wklib import archive
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        archive.write_day(gtmod.load(fx("gt_prev_sample.json")), self.root, geo="kr")
        archive.write_day(gtmod.load(fx("gt_now_sample.json")), self.root)
        self.st = statemod.new_state(brand="하늘 AI", pool=pool())
        self.st["field"] = {"name": "엔터테인먼트", "gt_categories": [4]}

    def tearDown(self):
        self.tmp.cleanup()

    def notes_(self, **kw):
        n = notes()
        n["issues"] = [{"name": "하늘 ai", "gt": ["하늘 ai"], "group": "우리", "verdict": "직접", "tf": None},
                       {"name": "별빛 콘서트", "gt": ["별빛 콘서트"], "group": "경쟁", "verdict": "지켜봄", "tf": None,
                        "line": "경쟁 이름과 겹쳐 살펴봄"}]
        n.update(kw)
        return n

    def build(self, n, st=None):
        return buildmod.build(fx("gt_now_sample.json"), n, prev_state=st or self.st, raw_dir=FX, archive_dir=self.root, mode="daily")

    def test_feed_rows(self):
        page, d, st, w = self.build(self.notes_())
        names = [r["name"] for r in d["category_feed"]]
        self.assertEqual(names, ["미스터트롯"])                 # 별빛 콘서트 는 살펴볼 만한 것에만
        r = d["category_feed"][0]
        self.assertEqual((r["bucket"], r["active"]), ("2만+", True))
        self.assertEqual(r["dod"]["status"], "새로 뜸")          # 12/15 목록에 없었음
        self.assertIn("카테고리 이슈 1건", d["headline"])
        rec = readj(os.path.join(self.root, "data/daily/2026-12-16.json"))
        self.assertEqual([x["name"] for x in rec["category_feed"]], ["미스터트롯"])
        self.assertTrue(rec["category_feed"][0]["feed"])
        self.assertEqual(rec["category_feed"][0]["tier"], "카테고리")

    def test_drops_logged(self):
        st = copy.deepcopy(self.st)
        statemod.merge_exclude(st, [{"word": "트롯", "why": "분야와 무관"}])
        page, d, _, _ = self.build(self.notes_(), st)
        self.assertEqual(d["category_feed"], [])
        self.assertEqual(d["category_feed_dropped"][0]["why"], "빼는 말 '트롯'")
        page2, d2, _, _ = self.build(self.notes_(category_drop=[{"name": "미스터트롯", "why": "방송 프로그램"}]))
        self.assertEqual(d2["category_feed_dropped"][0]["why"], "에이전트 판정으로 뺌: 방송 프로그램")

    def test_cap_and_no_field(self):
        n = self.notes_(category_feed_max=1)
        n["issues"] = n["issues"][:1]          # 별빛 콘서트 도 카테고리 후보가 된다 (5천+ < 2만+)
        _, d, _, _ = self.build(n)
        self.assertEqual([r["name"] for r in d["category_feed"]], ["미스터트롯"])
        self.assertEqual(d["category_feed_dropped"][0], {"name": "별빛 콘서트", "bucket": "5천+", "why": "카테고리 칸 상한(1건) 밖",
                                                         "source": "분류 안"})
        st = copy.deepcopy(self.st)
        st["field"] = {"name": "", "gt_categories": []}
        _, d2, _, _ = self.build(self.notes_(), st)
        self.assertEqual(d2["category_feed"], [])

    def test_period_uses_feed(self):
        self.build(self.notes_())
        page, d = buildmod.build_period(self.root, "week", "2026-12-16", prev_state=self.st)
        cat = [i for i in d["period"]["issues"] if i["tier"] == "카테고리"]
        self.assertEqual([i["name"] for i in cat], ["미스터트롯"])
        self.assertEqual(cat[0]["peak_bucket"], "2만+")

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render(self):
        st = copy.deepcopy(self.st)
        page = self.build(self.notes_(category_drop=["없는줄"]), st)[0]
        statemod.merge_exclude(st, ["트롯"])
        page2 = self.build(self.notes_(), st)[0]
        outs = []
        with tempfile.TemporaryDirectory() as t:
            for k, pg in enumerate((page, page2)):
                p = os.path.join(t, "p%d.html" % k)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(pg)
                outs.append(subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout)
        self.assertIn("<h2>카테고리 이슈 1건", outs[0])
        self.assertIn("미스터트롯", outs[0])
        self.assertIn("따로 조회하지 않고 급상승 목록 값만 썼어요", outs[0])
        self.assertIn("어제 대비 새로 뜸", outs[0])
        self.assertIn("카테고리 칸에서 뺀 줄", outs[1])
        self.assertIn("빼는 말 &#39;트롯&#39;", outs[1])


class V13TopicsTest(unittest.TestCase):
    """13차: 관심 주제어(TOPICS) — 가까운 줄을 카테고리 칸 위로"""
    setUp = V12CategoryFeedTest.setUp
    tearDown = V12CategoryFeedTest.tearDown
    build = V12CategoryFeedTest.build

    def notes_(self, **kw):
        n = V12CategoryFeedTest.notes_(self, **kw)
        n["issues"] = n["issues"][:1]          # 별빛 콘서트(5천+)도 카테고리 칸 후보 · 미스터트롯(2만+)이 구간은 더 큼
        return n

    def test_topic_hit_variants(self):
        from wklib import daily
        rules = readj(os.path.join(SKILL, "config", "select_rules.json"))
        self.assertEqual(daily.topic_hit(["ai 챗봇 추천"], "AI", rules), "AI")
        self.assertEqual(daily.topic_hit(["ai챗봇"], "챗봇", rules), "챗봇")              # 글자 종류 경계
        self.assertIsNone(daily.topic_hit(["seoul airport", "thai"], "AI", rules))        # 낱말 안에 숨은 ai 는 안 침
        self.assertEqual(daily.topic_hit(["인공지능 규제"], "AI", rules), "인공지능")      # 영문/한글 변형
        self.assertEqual(daily.topic_hit(["음성비서 추천"], "음성 비서", rules), "음성 비서")  # 띄어쓰기 무시
        self.assertEqual(daily.topic_hit(["openai agent"], "에이전트", rules), "agent")
        self.assertIsNone(daily.topic_hit(["클로드 듀엣"], "AI", rules))                  # 글자가 안 겹치면 에이전트 몫
        self.assertEqual(daily.topics_of(" AI, 챗봇,,ai , 에이전트"), ["AI", "챗봇", "에이전트"])

    def test_no_topics_same_as_before(self):
        _, d, st, _ = self.build(self.notes_())
        self.assertEqual([r["name"] for r in d["category_feed"]], ["미스터트롯", "별빛 콘서트"])
        self.assertNotIn("near", d["category_feed"][0])
        self.assertEqual(d["topics"], [])
        self.assertNotIn("topics", st["settings"])

    def test_near_first_and_saved(self):
        _, d, st, _ = buildmod.build(fx("gt_now_sample.json"), self.notes_(), prev_state=self.st, raw_dir=FX,
                                     archive_dir=self.root, mode="daily", topics=["콘서트"])
        self.assertEqual([r["name"] for r in d["category_feed"]], ["별빛 콘서트", "미스터트롯"])
        r = d["category_feed"][0]
        self.assertEqual((r["near"], r["near_by"], r["near_why"]), (True, "주제어", "관심 주제: 콘서트"))
        self.assertFalse(d["category_feed"][1]["near"])
        self.assertEqual(d["category_near_count"], 1)
        self.assertEqual(st["settings"]["topics"], ["콘서트"])
        self.assertEqual([c["name"] for c in d["category_candidates"]], ["별빛 콘서트", "미스터트롯"])  # (가) 먼저, 그다음 (나) 구간 순
        # 상한 1이면 가까운 줄이 남는다
        _, d1, _, _ = self.build(self.notes_(category_feed_max=1), st)
        self.assertEqual([r["name"] for r in d1["category_feed"]], ["별빛 콘서트"])          # 기록의 주제어를 이어 씀
        self.assertEqual(d1["category_feed_dropped"][-1]["why"], "카테고리 칸 상한(1건) 밖")
        # 새로 주면 바뀐다
        _, d2, st2, _ = buildmod.build(fx("gt_now_sample.json"), self.notes_(), prev_state=st, raw_dir=FX,
                                       archive_dir=self.root, mode="daily", topics=["트롯"])
        self.assertEqual(st2["settings"]["topics"], ["트롯"])
        self.assertEqual(d2["category_feed"][0]["name"], "미스터트롯")
        # 기록에 near 와 이유가 남는다
        rec = readj(os.path.join(self.root, "data/daily/2026-12-16.json"))
        self.assertEqual(rec["topics"], ["트롯"])
        self.assertEqual(rec["category_feed"][0]["near_why"], "관심 주제: 트롯")

    def test_agent_near(self):
        _, d, _, _ = buildmod.build(fx("gt_now_sample.json"), self.notes_(category_near=[{"name": "별빛 콘서트", "why": "AI 공연 연출"}]),
                                    prev_state=self.st, raw_dir=FX, archive_dir=self.root, mode="daily")
        r = d["category_feed"][0]
        self.assertEqual((r["name"], r["near_by"], r["near_why"]), ("별빛 콘서트", "에이전트", "AI 공연 연출"))

    def test_period_near(self):
        buildmod.build(fx("gt_now_sample.json"), self.notes_(), prev_state=self.st, raw_dir=FX,
                       archive_dir=self.root, mode="daily", topics=["콘서트"])
        _, d = buildmod.build_period(self.root, "week", "2026-12-16", prev_state=self.st)
        cat = [i for i in d["period"]["issues"] if i["tier"] == "카테고리"]
        self.assertEqual([i["name"] for i in cat], ["별빛 콘서트", "미스터트롯"])
        self.assertEqual((cat[0]["near"], cat[0]["near_why"], cat[0]["near_days"]), (True, "관심 주제: 콘서트", 1))

    def test_cli_env(self):
        with tempfile.TemporaryDirectory() as t:
            sj = os.path.join(t, "state.json")
            with open(sj, "w", encoding="utf-8") as f:
                json.dump(self.st, f, ensure_ascii=False)
            nj = os.path.join(t, "notes.json")
            with open(nj, "w", encoding="utf-8") as f:
                json.dump(self.notes_(), f, ensure_ascii=False)
            env = dict(os.environ, TOPICS="콘서트, AI")
            r = subprocess.run([sys.executable, CLI, "build", "--gt", fx("gt_now_sample.json"), "--notes", nj, "--state", sj,
                                "--raw", FX, "--archive-dir", self.root, "--out-dir", t], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("topics  콘서트, AI · 칸에 든 가까운 줄 4", r.stdout)
            self.assertIn("분류 밖 기타", r.stdout)
            self.assertIn("category-cand  별빛 콘서트", r.stdout)
            self.assertIn("가까움: 관심 주제: 콘서트", r.stdout)

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render(self):
        p1 = buildmod.build(fx("gt_now_sample.json"), self.notes_(), prev_state=self.st, raw_dir=FX,
                            archive_dir=self.root, mode="daily", topics=["콘서트"])[0]
        p2 = buildmod.build(fx("gt_now_sample.json"), self.notes_(), prev_state=self.st, raw_dir=FX,
                            archive_dir=self.root, mode="daily", topics=["챗봇"])[0]
        outs = []
        with tempfile.TemporaryDirectory() as t:
            for k, pg in enumerate((p1, p2)):
                p = os.path.join(t, "p%d.html" % k)
                with open(p, "w", encoding="utf-8") as f:
                    f.write(pg)
                outs.append(subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout)
        self.assertIn("관심 주제어:", outs[0])
        self.assertIn("관심 주제: 콘서트", outs[0])
        self.assertLess(outs[0].index("별빛 콘서트"), outs[0].index("미스터트롯"))
        self.assertIn("관심 주제어에 가까운 줄이 먼저", outs[0])
        self.assertIn("오늘은 관심 주제어(챗봇)에 가까운 급상승이 없어", outs[1])


class V14TopicsOutsideFieldTest(unittest.TestCase):
    """14차: 관심 주제어에 걸리는 급상승은 고객 분야 분류 밖에서도 카테고리 칸으로"""
    setUp = V12CategoryFeedTest.setUp
    tearDown = V12CategoryFeedTest.tearDown
    notes_ = V13TopicsTest.notes_

    def build(self, n, topics=None, st=None):
        return buildmod.build(fx("gt_now_sample.json"), n, prev_state=st or self.st, raw_dir=FX, archive_dir=self.root,
                              mode="daily", topics=topics)

    def test_two_sources(self):
        _, d, _, _ = self.build(self.notes_(), ["AI"])           # 분야는 엔터테인먼트(4), AI 줄은 기타(11)에 있음
        f = d["category_feed"]
        self.assertEqual([r["name"] for r in f], ["노바", "nova", "피망", "미스터트롯", "별빛 콘서트"])
        self.assertEqual((f[0]["source"], f[0]["category_name"], f[0]["near_why"]), ("분류 밖", "기타", "관심 주제: AI"))
        self.assertEqual((f[3]["source"], f[3]["category_name"], f[3].get("near")), ("분류 안", "엔터테인먼트", False))
        names = [r["name"] for r in f]
        self.assertNotIn("하늘 ai", names)                       # 직접 관련은 그쪽에만
        self.assertNotIn("약", names)                            # 분류 밖이고 주제어에 안 걸리면 오지 않는다
        self.assertNotIn("약", [x["name"] for x in d["category_feed_dropped"]])
        self.assertIn("로또 1등", [x["name"] for x in d["category_feed_dropped"]])   # 'ai' 가 걸려도 잡음 패턴은 뺀다
        cands = d["category_candidates"]
        self.assertEqual([c["source"] for c in cands[:3]], ["분류 밖"] * 3)
        rec = readj(os.path.join(self.root, "data/daily/2026-12-16.json"))
        self.assertEqual([(x["name"], x["source"]) for x in rec["category_feed"]][:1], [("노바", "분류 밖")])

    def test_cap_keeps_topic_rows(self):
        _, d, _, _ = self.build(self.notes_(category_feed_max=2), ["AI"])
        self.assertEqual([r["name"] for r in d["category_feed"]], ["노바", "nova"])
        self.assertEqual(d["category_feed_dropped"][-1]["source"], "분류 안")

    def test_agent_drop_letter_only_hit(self):
        # 피망은 묶인 검색어 'ai 에이전트' 때문에 글자만 걸림 → 에이전트가 뺀다, 이유는 남는다
        _, d, _, _ = self.build(self.notes_(category_drop=[{"name": "피망", "why": "채소 이름, 주제 다름"}]), ["AI"])
        self.assertNotIn("피망", [r["name"] for r in d["category_feed"]])
        x = next(x for x in d["category_feed_dropped"] if x["name"] == "피망")
        self.assertEqual((x["why"], x["source"]), ("에이전트 판정으로 뺌: 채소 이름, 주제 다름", "분류 밖"))

    def test_topics_without_field(self):
        st = copy.deepcopy(self.st)
        st["field"] = {"name": "", "gt_categories": []}
        _, d, _, _ = self.build(self.notes_(), ["AI"], st)
        self.assertEqual([r["name"] for r in d["category_feed"]], ["노바", "nova", "피망"])
        _, d2, _, _ = self.build(self.notes_(), None, st)
        self.assertEqual(d2["category_feed"], [])

    def test_no_topics_unchanged(self):
        _, d, _, _ = self.build(self.notes_())
        self.assertEqual([(r["name"], r["source"]) for r in d["category_feed"]], [("미스터트롯", "분류 안"), ("별빛 콘서트", "분류 안")])

    @unittest.skipUnless(__import__("shutil").which("node"), "node 없음")
    def test_render(self):
        page = self.build(self.notes_(), ["AI"])[0]
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "p.html")
            with open(p, "w", encoding="utf-8") as f:
                f.write(page)
            out = subprocess.run(["node", os.path.join(HERE, "render_check.js"), p], capture_output=True, text=True).stdout
        self.assertIn("관심 주제: AI", out)
        self.assertIn("다른 분류: 기타", out)
        self.assertIn("관심 주제어에 걸린 줄은 다른 구글 분류에서도 가져와요", out)


class V15DayOverDayRenameTest(unittest.TestCase):
    """15차: 어제 브리핑에 있던 이슈가 오늘 다른 대표 줄·시작 시각으로 잡혀도 '새로 뜸'이 아니다
    (12/18 실행: 뮤즈 — 어제 '뉴스1' 줄, 오늘 '폴스타' 줄 / 클로드듀엣 — 어제 '앤트로픽' 줄)"""

    @staticmethod
    def gt(rows, cap):
        return {"items": [dict({"related": [], "category_ids": [11], "growth": None, "end": None}, **r) for r in rows],
                "captured_at": cap}

    def setUp(self):
        from wklib import daily
        self.d = daily
        self.y = self.gt([{"keyword": "뉴스1", "bucket": "5천+", "volume": 5000, "start": "2026-12-17T01:00+09:00",
                           "end": "2026-12-17T18:10+09:00", "active": False},
                          {"keyword": "앤트로픽", "bucket": "1만+", "volume": 10000, "start": "2026-12-17T17:20+09:00", "active": True}],
                         "2026-12-17T18:42+09:00")
        self.t = self.gt([{"keyword": "폴스타", "bucket": "5천+", "volume": 5000, "start": "2026-12-14T14:30+09:00",
                           "end": "2026-12-15T16:00+09:00", "active": False},
                          {"keyword": "클로드듀엣", "bucket": "200+", "volume": 200, "start": "2026-12-11T10:40+09:00",
                           "end": "2026-12-11T16:00+09:00", "active": False}],
                         "2026-12-18T09:04+09:00")
        self.rec = {"date": "2026-12-17", "issues": [
            {"id": "ie85db286", "name": "뮤즈", "google_name": "뉴스1", "merged": ["뉴스1"], "bucket": "5천+", "volume": 5000,
             "start": "2026-12-17T01:00+09:00", "active": False},
            {"id": "i6b738a24", "name": "클로드 듀엣", "google_name": "앤트로픽", "merged": ["앤트로픽"], "bucket": "1만+",
             "volume": 10000, "start": "2026-12-17T17:20+09:00", "active": True}]}
        self.aliases = [["뮤즈", "muse", "뮤즈 ai"], ["클로드 듀엣", "클로드듀엣"]]

    def K(self, x):
        ks = set(text.compact(q) for q in [x.get("name"), x.get("google_name")] + list(x.get("merged") or []) if q)
        for g in self.aliases:
            if ks & set(text.compact(y) for y in g):
                ks |= set(text.compact(y) for y in g)
        return ks

    def dod(self, issue, rec=None):
        yp = self.d.find_yday_issue(self.rec if rec is None else rec, issue.get("id"), self.K(issue), self.K)
        return self.d.day_over_day(self.K(issue), self.t, self.y, self.t["captured_at"], yday_issue=yp,
                                   yday_keys=self.K(yp) if yp else None)

    def test_bug_reproduced_without_record(self):
        muse = {"id": "ie85db286", "name": "뮤즈", "google_name": "폴스타", "merged": ["폴스타"]}
        self.assertEqual(self.d.day_over_day(self.K(muse), self.t, self.y, self.t["captured_at"])["label"], "새로 뜸")

    def test_renamed_rows_not_new(self):
        muse = {"id": "ie85db286", "name": "뮤즈", "google_name": "폴스타", "merged": ["폴스타"]}
        r = self.dod(muse)
        self.assertEqual(r["label"], "이어짐")
        self.assertIn("어제는 '뉴스1'", r["note"])
        self.assertIn("오늘은 '폴스타'(12-14 14:30 시작)", r["note"])
        duet = {"id": "i6b738a24", "name": "클로드듀엣", "google_name": "", "merged": ["클로드듀엣"]}
        r = self.dod(duet)
        self.assertEqual((r["label"], r["prev_bucket"]), ("식음", "1만+"))     # 어제 1만+ 진행 중 → 오늘 200+ 끝남

    def test_alias_and_id(self):
        # id 가 달라도 별칭(muse ↔ 뮤즈)으로 같은 이슈
        r = self.dod({"id": "other", "name": "muse", "merged": ["폴스타"]})
        self.assertEqual(r["label"], "이어짐")
        # 이름이 전혀 안 겹쳐도 id 가 같으면 같은 이슈
        r = self.dod({"id": "ie85db286", "name": "폴스타", "merged": []})
        self.assertEqual(r["label"], "이어짐")

    def test_record_only_and_truly_new(self):
        # 어제 급상승 파일에 그 이슈의 줄이 하나도 없어도 어제 기록 값으로 비교
        y_empty = self.gt([], "2026-12-17T18:42+09:00")
        yp = self.rec["issues"][0]
        r = self.d.day_over_day({"폴스타"}, self.t, y_empty, self.t["captured_at"], yday_issue=yp, yday_keys=self.K(yp))
        self.assertEqual((r["label"], r["prev_bucket"]), ("이어짐", "5천+"))
        # 어제 기록에도 어제 줄에도 없는 이슈는 그대로 '새로 뜸'
        r = self.dod({"id": "x1", "name": "새 이름", "merged": ["폴스타"]}, rec={"issues": []})
        self.assertEqual(r["label"], "새로 뜸")

    def test_build_uses_yesterday_record(self):
        from wklib import archive
        with tempfile.TemporaryDirectory() as root:
            prev = gtmod.load(fx("gt_prev_sample.json"))
            prev["items"] = [it for it in prev["items"] if "별빛" not in it["keyword"]] + [
                dict(prev["items"][0], keyword="구름 공연", related=["구름 공연"], bucket="5천+", volume=5000,
                     start="2026-12-15T08:00+09:00", end=None, active=True, category_ids=[4])]
            archive.write_day(prev, root, geo="kr")
            archive.write_day(gtmod.load(fx("gt_now_sample.json")), root)
            n = notes()
            n["issues"] = [{"name": "별빛 콘서트", "gt": ["별빛 콘서트"], "group": "경쟁", "verdict": "지켜봄", "tf": None}]
            yrec = {"date": "2026-12-15", "issues": [{"id": "x", "name": "별빛 콘서트", "google_name": "구름 공연",
                                                       "merged": ["구름 공연"], "bucket": "5천+", "volume": 5000}]}
            _, d, _, _ = buildmod.build(fx("gt_now_sample.json"), n, prev_state=statemod.new_state(pool=pool()), raw_dir=FX,
                                        archive_dir=root, mode="daily", yday_record=yrec)
            i = next(i for i in d["issues"] if i["name"] == "별빛 콘서트")
            self.assertNotEqual(i["dod"]["label"], "새로 뜸")
            self.assertIn("어제는 '구름 공연'", i["dod"]["note"])
            _, d0, _, _ = buildmod.build(fx("gt_now_sample.json"), n, prev_state=statemod.new_state(pool=pool()), raw_dir=FX,
                                         archive_dir=root, mode="daily")
            self.assertEqual(next(i for i in d0["issues"] if i["name"] == "별빛 콘서트")["dod"]["label"], "새로 뜸")


if __name__ == "__main__":
    unittest.main()
