"""진학 참고 검증: 수능 최저 계산과 9등급 환산. 실행:  python -m unittest discover -s grade_lab/tests -v"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import admissions as ad  # noqa: E402


def rule_of(name, label="", univ=None):
    g = next(x for x in ad.RULES if x["name"] == name and univ in (None, x["univ"]))
    return next(r for lb, r in g["rules"] if label in lb)


class MinRule(unittest.TestCase):
    def test_yonsei_separate_science_and_caps(self):
        rule = rule_of("종합인재형", "인문")
        g = {"국어": 2, "수학": 4, "영어": 3, "사회": 2, "과학": 5, "한국사": 4}
        ok, how = ad.check_min(rule, g)
        self.assertTrue(ok)                                   # 국어2 + 사회2 = 4, 영어 3, 한국사 4
        self.assertFalse(ad.check_min(rule, dict(g, 영어=4))[0])
        self.assertFalse(ad.check_min(rule, dict(g, 국어=5, 수학=5))[0])   # 국·수 중 하나는 꼭: 5 + 2 = 7
        nat = rule_of("종합인재형", "자연")
        self.assertFalse(ad.check_min(nat, dict(g, 수학=4))[0])           # 수학 포함 2개: 4 + 2 = 6

    def test_hanyang_each_three(self):
        rule = rule_of("추천형", "자연", "한양대")
        self.assertTrue(ad.check_min(rule, {"국어": 3, "수학": 3, "영어": 2, "사회": 4, "과학": 3})[0])
        self.assertFalse(ad.check_min(rule, {"국어": 3, "수학": 4, "영어": 2, "사회": 1, "과학": 1})[0])   # 수학 4

    def test_skku_five_areas(self):
        rule = rule_of("융합인재")
        self.assertTrue(ad.check_min(rule, {"국어": 3, "수학": 4, "영어": 2, "사회": 1, "과학": 6})[0])   # 사1 영2 국3 = 6


    def test_korea_univ_academic(self):
        rule = rule_of("학업우수전형")
        g = {"국어": 2, "수학": 3, "영어": 2, "사회": 2, "과학": 4, "한국사": 4}
        ok, how = ad.check_min(rule, g)
        self.assertTrue(ok)                                   # 2+3+2+2(탐구 상위1) = 9
        self.assertIn("= 9", how)
        self.assertFalse(ad.check_min(rule, dict(g, 수학=4))[0])     # 10
        self.assertFalse(ad.check_min(rule, dict(g, 한국사=5))[0])   # 한국사 5등급

    def test_pnu_must_include_math(self):
        rule = rule_of("교과우수전형", "자연과학")
        g = {"국어": 1, "수학": 4, "영어": 1, "사회": 1, "과학": 1}
        self.assertTrue(ad.check_min(rule, g)[0])             # 수학 포함 2개: 수학4 + 1 = 5 → 5 이내라 충족
        g["수학"] = 5
        self.assertFalse(ad.check_min(rule, g)[0])

    def test_two_subject_average(self):
        rule = dict(rule_of("교과우수전형", "의예"), tam="avg2")
        ok, how = ad.check_min(rule, {"국어": 3, "수학": 1, "영어": 3, "사회": 1, "과학": 2})
        self.assertFalse(ok)                                  # 수학1 + 탐구 평균1.5 + 국어3 = 5.5 > 4
        self.assertIn("5.5", how)

    def test_pnu_medicine_uses_two_subject_average(self):
        rule = rule_of("교과우수전형", "의예과")
        g = {"국어": 2, "수학": 1, "영어": 3, "사회": 1, "과학": 4}
        self.assertFalse(ad.check_min(rule, g)[0])                 # 수1 + 국2 + 탐구 평균 2.5 = 5.5 (상위 1과목이면 4로 충족)
        best1 = rule_of("교과우수전형", "치의예")
        self.assertTrue(ad.check_min(best1, g)[0])                 # 치의예·한의는 상위 1과목: 수1 + 탐1 + 국2 = 4
        ok, _ = ad.check_min(rule, {"국어": 1, "수학": 1, "영어": 1, "사회": 1})   # 과학 결시여도 멈추지 않는다
        self.assertTrue(ok)                                        # 탐구 없이 국·수·영으로 3

    def test_none_rule(self):
        self.assertEqual(ad.check_min(None, {}), (True, "최저 없음"))


class Convert(unittest.TestCase):
    def test_to_9(self):
        # 부산교육청 실측 대응표(표 2-A) 원표 값은 그대로, 사이는 직선으로
        import grade_conv as gc
        self.assertEqual(ad.to_9(0), 1.0)
        self.assertAlmostEqual(ad.to_9(0.68), 1.28)
        self.assertAlmostEqual(ad.to_9(16.58), 3.30)
        self.assertAlmostEqual(ad.to_9(49.96), 5.03)
        self.assertAlmostEqual(ad.to_9(100), 9.0)
        self.assertTrue(2.25 < ad.to_9(6) < 2.39)
        self.assertAlmostEqual(gc.top_from_avg5(1.42), 5.44)
        self.assertAlmostEqual(gc.eq9_from_avg5(2.5), 4.18)
        self.assertAlmostEqual(gc.top_from_avg5(55 / 39), 5.315498575, places=6)     # 선생님 엑셀 2번 시트 보간 결과와 같다
        self.assertAlmostEqual(gc.eq9_from_avg5(55 / 39), 2.230512821, places=6)
        self.assertEqual(len(gc.TABLE), 29)
        # 예전 방식(과목 하나의 비율표)보다 평균 등급을 덜 좋게 본다: 상위 10%는 9등급 평균 약 2.8
        self.assertTrue(2.7 < ad.to_9(10) < 2.9)

    def test_verdict(self):
        self.assertEqual(ad.verdict(1.5, 2.0, 2.3), "안정")
        self.assertEqual(ad.verdict(2.2, 2.0, 2.3), "적정")
        self.assertEqual(ad.verdict(2.7, 2.0, 2.3), "소신")
        self.assertEqual(ad.verdict(3.0, 2.0, 2.3), "도전")
        self.assertIsNone(ad.verdict(2.0, None, None))

    def test_document_screening_is_not_called_safe(self):
        """종합전형에는 안정·적정을 붙이지 않는다."""
        self.assertEqual([ad.overlap(x, 2.0, 2.3) for x in (1.5, 2.7, 3.0)], ["범위 안", "범위 근처", "범위 밖"])
        o = {"pos": {"top": 5}, "scale": 5, "overall": 1.4, "mocks": []}
        if not ad.load_cuts():
            self.skipTest("배포용에는 합격선 자료가 없다")
        got = {u["v"] for g in ad.build(o)["groups"] if g["r"]["track"] == "학생부종합" for u in g["units"]}
        self.assertTrue(got and got <= {"범위 안", "범위 근처", "범위 밖", "실기"}, got)

    def test_table_never_mixes_tracks(self):
        """한 줄에 다른 전형의 최저·교과 점수·선배 기록을 섞지 않는다."""
        import visuals
        g = {"국어": 3, "수학": 3, "영어": 3, "사회": 3, "과학": 3, "한국사": 3}
        o = {"pos": None, "scale": 5, "overall": None, "mocks": [{"label": "3월", "areas": {k: {"grade": v} for k, v in g.items()}}]}
        al = {"by_pane": {"부산대": [{"track": "학생부교과", "near_n": 7, "near_ok": 2}, {"track": "학생부종합", "near_n": 3, "near_ok": 3}]}}
        rows = visuals.univ_rows(ad.build(o), None, {"ok": True, "gyogwa": {"score": 78.95}}, al)
        pnu = {r["name"]: r for r in rows if r["univ"] == "부산대"}
        a, b = pnu["교과우수전형"], pnu["서류전형(신설)"]
        self.assertEqual((a["near_ok"], a["near_n"], a["lines"][1]["count"], a["lines"][1]["state"]), (2, 7, "0/1", "1등급 모자람"))
        self.assertIn("78.95", a["score"])
        self.assertEqual((b["near_ok"], b["near_n"], b["lines"][0]["count"]), (3, 3, "1/1"))
        self.assertNotIn("78.95", b["score"])
        h = visuals.univ_table(rows, ["부산대"], True)
        self.assertIn("사례 3건", h)                           # 적은 사례는 비율로 적지 않는다
        self.assertEqual(h.count("<tr"), h.count("</tr>"))
        self.assertEqual(h.count("<tbody"), h.count("</tbody>"))

    def test_table_folds_by_university(self):
        """대학마다 한 줄. 최저를 맞춘 대학만 펼쳐 두고, 접힌 줄에는 가장 가까운 기준을 보인다."""
        import visuals
        ln = lambda label, short=None, ok=False: {"label": label, "text": "글", "hist": [], "count": "0/1", "ok": ok, "short": short, "state": "맞춤" if ok else f"{short}등급 모자람"}  # noqa: E731
        row = lambda u, *ls: {"univ": u, "type": "교과", "name": "추천형", "lines": list(ls), "first": True, "score": "—", "near_n": 0, "near_ok": 0}  # noqa: E731
        rows = [row("가대", ln("인문", 5), ln("자연", 2)), row("나대", ln("인문", 1), ln("자연", ok=True)), row("다대", ln("인문", 9), ln("자연", 8)), row("라대", ln("전체", 1))]
        h = visuals._track_table(rows, "교과", ["다대"], False, None)
        part = {u: h.split(f"data-go='{u}'")[1].split("<tbody class='uone")[0] for u in ("가대", "나대", "다대", "라대")}
        self.assertIn("<tbody class='umore' hidden>", part["가대"])
        self.assertIn("2등급 모자람", part["가대"].split("</tbody>")[0])
        self.assertNotIn("5등급 모자람", part["가대"].split("</tbody>")[0])
        self.assertIn("5등급 모자람", part["가대"])                    # 접혀 있어도 자료는 모두 있다
        for u in ("나대",):
            self.assertIn("<tbody class='umore'>", part[u])
        self.assertNotIn("umore", part["라대"])
        self.assertLess(h.index("다대"), h.index("가대"))
        two = [dict(row("가대", ln("인문", 5)), name="갑", score="11점"), dict(row("가대", ln("인문", 2)), name="을", first=False, score="22점")]
        head = visuals._track_table(two, "교과", [], False, None).split("data-go='가대'")[1].split("</tbody>")[0]
        self.assertIn("을 외 1개", head)                               # 이름·기준·점수를 다른 전형과 섞지 않는다
        self.assertIn("22점", head)
        self.assertNotIn("11점", head)

    def test_rural(self):
        import rural
        d = rural.load()
        if not d["rows"]:
            self.skipTest("배포용에는 이 자료가 없다")
        self.assertEqual((d["year"], len(d["rows"])), (2027, 138))
        self.assertIn("학생부80+서류20", rural.pane_html("부산대"))
        self.assertIn("진주교육대학교", rural.pane_html("교대"))
        self.assertNotIn("ERICA", rural.pane_html("한양대"))        # 다른 캠퍼스는 본교 탭에 넣지 않는다
        self.assertEqual(rural.table_html(["전남대"]).count("data-kind="), 138)

    def test_regional_rules(self):
        def rule(univ, name, unit):
            g = next(g for g in ad.RULES if g["univ"] == univ and g["name"] == name)
            return next(r for u, r in g["rules"] if unit in u)
        A = {"국어": 4, "수학": 3, "영어": 3, "사회": 2, "과학": 5, "한국사": 1}
        self.assertTrue(ad.judge(rule("충북대", "학생부교과전형", "인문"), A)[0])
        self.assertTrue(ad.judge(rule("전북대", "일반학생·지역인재", "공학"), dict(A, 과학=5))[0])
        self.assertFalse(ad.judge(rule("전북대", "일반학생·지역인재", "수학과학교육"), dict(A, 과학=5))[0])    # 수학 3 + 과학 5 > 7
        self.assertTrue(ad.judge(rule("건국대", "KU지역균형", "인문"), A)[0])          # 한국사 1 + 탐구 2 + 영어 3
        hd = rule("한동대", "G-Challenge", "전 학부")
        self.assertEqual((ad.rule_text(hd), ad.judge(hd, A)[0], ad.judge(hd, dict(A, 영어=2))[0]), ("영어 2등급 이내", False, True))
        vet = rule("경상국립대", "일반전형·지역인재전형", "수의예")                       # 탐구 평균 2.5 → 2
        self.assertTrue(ad.judge(vet, {"국어": 3, "수학": 2, "영어": 2, "사회": 2, "과학": 3})[0])
        self.assertIn("과학 포함", ad.rule_text(rule("경상국립대", "일반전형·지역인재전형", "화학교육")))

    def test_univ_info(self):
        import json
        import tempfile
        from unittest import mock

        import univinfo as ui
        real = json.loads(ui.FILE.read_text(encoding="utf-8"))["rows"]
        self.assertEqual(ui.problems(real), [])                      # 출처 없는 내용은 싣지 않는다
        self.assertEqual(ui.table_html(["건국대"]).count("data-kind="), len(real))     # 그림으로 바꿔도 글과 출처는 하나도 빠지지 않는다
        row = {"univ": "가나대", "kind": "open", "what": "자유전공", "text": "<b>설명", "src": "가짜 문서 1쪽", "pane": "고려대"}
        self.assertEqual(len(ui.problems([row, dict(row, src=""), dict(row, kind="x")])), 2)
        self.assertIn("확인된 것 없음: 계약학과", ui.pane_html("서울대"))
        self.assertIn("2028 시행계획 기준", ui.pane_html("부산대"))
        self.assertIn("고려대 세종캠퍼스 · 캠퍼스 지위", ui.pane_html("고려대"))
        self.assertEqual(ui.pane_html("사관학교"), "")
        self.assertNotIn("<a", ui._link("javascript:alert(1)"))
        self.assertIn("href='https://a.kr/%EA%B0%80%20%EB%82%98.pdf'", ui._link("https://a.kr/가 나.pdf"))
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            f = Path(t) / "i.json"
            f.write_text(json.dumps({"updated": "2026-12-25", "rows": [row, dict(row, src="", what="근거없음")]}), encoding="utf-8")
            with mock.patch.object(ui, "FILE", f):
                h, tb = ui.pane_html("고려대"), ui.table_html(["고려대"])
                self.assertIn("가나대 · 자유전공", h)
                self.assertIn("&lt;b&gt;설명", h)
                self.assertNotIn("근거없음", h + tb)
                self.assertIn("아직 자료 없음: 캠퍼스·분교", h)
                self.assertNotIn("확인된 것 없음", h)
                self.assertNotIn("가나대", ui.pane_html("연세대"))
                self.assertEqual(tb.count("data-kind="), 1)

    def test_univ_look_matches_text(self):
        """그림의 값은 univ_info.json의 글에 근거가 있어야 한다."""
        import re

        import univinfo as ui
        import univlook as ul
        look, rows = ul.load(), ui.load()["rows"]
        text = lambda k, f: " ".join(r["text"] + r["what"] for r in rows if r["kind"] == k and f(r))  # noqa: E731
        nums = lambda s: set(re.findall(r"\d+(?:\.\d+)?", s))  # noqa: E731
        for u, c in look["campus"].items():
            t = text("campus", lambda r: ui.pane(r) == u or r["univ"] == u)  # noqa: B023
            self.assertTrue(t, u)
            self.assertLessEqual(nums(c["note"] + c["double"][1] + c["move"][1]), nums(t), u)
            self.assertIn(c["type"], ("branch", "one"))
            self.assertEqual(c["type"] == "branch", any(a[2] == "분교" for a in c["at"]), u)
            self.assertEqual(c["type"] == "branch", "법적 분교" in t or "본·분교 체제" in t, u)
        self.assertEqual({u for u, c in look["campus"].items() if c["type"] == "branch"}, {"연세대", "고려대", "한양대", "동국대", "건국대"})
        for u, d in look["double"].items():
            t = text("double", lambda r: r["univ"] == u)  # noqa: B023
            self.assertTrue(t, u)
            if d["cap"] and d["cap"] < 100:
                self.assertRegex(t, rf"{d['cap']}%", u)
            self.assertLessEqual({n for n in nums(d["gnote"]) | nums(d["mnote"]) if "." in n or int(n) > 4}, nums(t), u)
        both = {r["univ"] for r in rows if r["kind"] == "double"}
        self.assertEqual(set(look["double"]), both)

    def test_southeast_univs(self):
        """부산·울산·경남 대학: 원문에서 옮긴 기준 몇 가지를 값으로 확인한다."""
        import univdata
        here = [(n, p) for n, ar, p in univdata.univs() if "부산·울산·경남" in ar]
        self.assertEqual([n for n, p in here if not p], [])                     # 권역의 모든 대학에 자세한 탭이 있다
        for n, _ in here:
            self.assertEqual(ad.UNIVS.count(univdata.alumni.pane_of(n)), 1, n)
        for u in ("동아대", "국립창원대", "신라대"):
            self.assertTrue(all("2028" in g["src"] for g in ad.RULES if g["univ"] == u), u)
        self.assertEqual(univdata.alumni.pane_of("부산가톨릭대학교"), "부산가톨릭대")      # 부산대로 묶이지 않는다
        self.assertEqual(univdata.alumni.pane_of("창원대학교"), "국립창원대")

        def ok(univ, name, unit, **k):
            m = {"국어": 5, "수학": 5, "영어": 5, "사회": 5, "과학": 5, "한국사": 1, **k}
            return ad.judge(rule_of(name, unit, univ), m)[0]
        self.assertEqual(ad.rule_text(rule_of("지역인재전형", "그 밖", "경성대")), "국·수·영·탐 중 1개 5등급 이내")
        self.assertTrue(ok("경성대", "지역인재전형", "그 밖"))
        self.assertFalse(ok("동아대", "교과성적우수자·교과진로우수자전형", "인문"))
        self.assertTrue(ok("동아대", "교과성적우수자·교과진로우수자전형", "인문", 사회=4))
        self.assertTrue(ok("동아대", "지역인재종합전형", "의예", 국어=1, 수학=1, 사회=2, 과학=3))      # 탐구 2.5는 2로 버림
        self.assertFalse(ok("동의대", "일반고교과전형", "한의예", 국어=1, 수학=2, 사회=2, 과학=3))      # 여기는 버리지 않는다
        self.assertFalse(ok("국립한국해양대", "교과성적우수자전형", "해사", 국어=1, 영어=5, 수학=5))      # 국어는 세지 않는다
        self.assertTrue(ok("국립부경대", "교과성적우수인재·지역혁신인재전형", "자연계", 수학=4, 영어=4))
        self.assertFalse(ok("국립부경대", "교과성적우수인재·지역혁신인재전형", "자연계", 국어=3, 수학=6, 영어=3))   # 수학을 꼭 넣는다
        self.assertFalse(ok("인제대", "의예·약학전형", "의예", 국어=1, 수학=1, 영어=1, 과학=3))
        self.assertTrue(ok("인제대", "의예·약학전형", "의예", 국어=2, 수학=2, 영어=2, 과학=2))
        self.assertIsNone(rule_of("일반·가야인재·지역인재전형", "", "가야대"))

    def test_cut_data_loaded(self):
        rows = ad.load_cuts()
        if not rows:
            self.skipTest("배포용에는 이 자료가 없다")
        self.assertEqual({r["대학"] for r in rows}, {"서울대", "연세대", "고려대", "성균관대", "한양대", "부산대", "경북대"})
        for g in ad.RULES:                                     # 합격선을 이으려는 전형 이름이 자료에 실제로 있다
            if g["cut_from"]:
                self.assertTrue(any(r["대학"] == g["univ"] and r["전형_2027"] == g["cut_from"] for r in rows), g["name"])
        self.assertTrue(any(r["전형_2027"] == "학업우수" for r in rows))


if __name__ == "__main__":
    unittest.main()
