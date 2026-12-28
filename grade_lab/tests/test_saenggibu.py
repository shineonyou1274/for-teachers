"""나이스 학교생활기록부 PDF(교과학습발달상황) 읽기·저장·학생 카드 검증. 실행:  python -m unittest discover -s grade_lab/tests -v
가상 PDF는 fixtures/make_saenggibu.py로 만든다(개발용). 실제 학생부는 저장소에 넣지 않는다."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX = Path(__file__).parent / "fixtures"
sys.path.insert(0, str(ROOT))

try:
    import pdfplumber  # noqa: F401
    HAVE = True
except ImportError:
    HAVE = False

import store  # noqa: E402

ADMIN = {"id": None, "name": "관리자", "is_admin": 1, "must_change": 0, "active": 1, "assignments": [], "csrf": "t"}
KEY = lambda r: (r["grade"], r["kind"], r["semester"], r["subject"])  # noqa: E731


@unittest.skipUnless(HAVE, "pdfplumber가 설치되어 있지 않음 (pip install pdfplumber)")
class Read(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import saenggibu
        cls.sg = saenggibu
        cls.res = saenggibu.read_pdf(FIX / "saenggibu_sample.pdf")
        cls.truth = json.loads((FIX / "saenggibu_sample.truth.json").read_text(encoding="utf-8"))

    def test_detect(self):
        self.assertTrue(self.sg.is_saenggibu(FIX / "saenggibu_sample.pdf"))
        self.assertFalse(self.sg.is_saenggibu(FIX / "tongjipyo_sample.pdf"))

    def test_every_value_matches_truth(self):
        self.assertEqual(self.res["problems"], [])
        self.assertEqual(len(self.res["students"]), 2)                    # 한 파일에 두 명: 쪽 번호로 나눔
        for got, want in zip(self.res["students"], self.truth["students"]):
            self.assertEqual(got["problems"], [])
            for k in ("name", "class", "number", "school_year", "cur_grade", "history"):
                self.assertEqual(got[k], want[k], k)
            rows = [{k: r[k] for k in want["rows"][0]} for r in got["rows"]]
            self.assertEqual(sorted(rows, key=KEY), sorted(want["rows"], key=KEY))

    def test_continued_table_and_wrapped_names(self):
        a = self.res["students"][0]
        g2 = [r["subject"] for r in a["rows"] if r["grade"] == 2 and r["kind"] == "일반"]
        self.assertEqual(g2, ["문학", "대수", "영어Ⅰ", "물리학", "화학"])     # 머리줄 없이 다음 쪽으로 이어진 표
        self.assertIn("인공지능 기초", [r["subject"] for r in a["rows"]])

    def test_reads_texts_and_joins_lines(self):
        """세특·창체·행특 글이 원문 그대로 이어진다(칸 끝에서 잘린 낱말, 쪽을 넘어간 글, 한 칸에 든 여러 과목)."""
        got = {(t["grade"], t["area"], t["subject"]): t["body"] for t in self.res["students"][0]["texts"]}
        self.assertEqual(got, {(g, a, s): b for g, a, s, b in self.truth["students"][0]["texts"]})
        self.assertEqual(self.res["students"][1]["texts"], [])

    def test_leaves_private_things_out(self):
        """주민등록번호·담임 이름·학적·독서는 결과 어디에도 없어야 한다."""
        blob = json.dumps(self.res, ensure_ascii=False)
        for word in ("900101", "1234567", "박담임", "이담임", "가상 도서", "입학", "성별"):
            self.assertNotIn(word, blob)

    def test_joining_rules(self):
        words = {"실험을": 3, "탐구를": 2, "과정에서": 1}
        for a, b, want in (("이 실", "험을 함", "이 실험을 함"), ("탐구를", "진행함", "탐구를 진행함"), ("과정", "에서 봄", "과정에서 봄"), ("값", "을 잼", "값을 잼"), ("함", ". 다음", "함. 다음")):
            self.assertEqual(self.sg.join_lines(a + "\n" + b, words), want)

    def test_colon_in_text_is_not_a_subject(self):
        got = self.sg.split_subjects("문학: 시를 읽음.\n참고: 출처를 밝힘.\n독서와\n작문: 글을 씀.", ["문학", "독서와 작문"])
        self.assertEqual([s for s, _ in got], ["문학", "독서와 작문"])
        self.assertIn("참고: 출처를", got[0][1])

    def test_credit_check_catches_error(self):
        res = self.sg.read_pdf(FIX / "saenggibu_broken.pdf")
        self.assertTrue(any("이수학점 합계 9" in p and "읽은 과목: 1학기 공통국어1 4, 1학기 공통수학1 4" in p
                            for p in res["students"][0]["problems"]))

    def test_year_of(self):
        a = self.res["students"][0]
        self.assertEqual((self.sg.year_of(a, 1), self.sg.year_of(a, 2)), (2025, 2026))


@unittest.skipUnless(HAVE, "pdfplumber가 설치되어 있지 않음")
class Save(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.d = Path(self.tmp.name)
        self.con = store.connect(self.d / "t.db")

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def roster(self):
        store.import_roster(self.con, 2025, [{"hakbun": "1511", "name": "김가상"}, {"hakbun": "1204", "name": "이가상"}])
        store.import_roster(self.con, 2026, [{"hakbun": "2307", "name": "김가상"}, {"hakbun": "2308", "name": "이가상"}])

    def uid(self, hb="2307"):
        return self.con.execute("SELECT uid FROM enrollments WHERE school_year=2026 AND hakbun=?", (hb,)).fetchone()[0]

    def test_save_and_reimport(self):
        self.roster()
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertEqual((rep["exam_id"], rep["saved"], rep["held"]), ("학생부", 2, []))
        rows = self.con.execute("SELECT school_year, grade, semester, subject, raw, avg, achievement, rank_grade, takers "
                                "FROM naesin_official WHERE uid=? AND subject='공통국어1'", (self.uid(),)).fetchall()
        self.assertEqual(rows, [(2025, 1, 1, "공통국어1", 91, 70.2, "A", 1, 252)])
        again = store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertEqual((again["saved"], again["same"]), (0, 2))
        self.assertIn("학생부 2025학년도 1학기 고1: 2명", store.status(self.con))

    def test_changed_value_is_held_unless_replace(self):
        self.roster()
        store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.con.execute("UPDATE naesin_official SET rank_grade=5 WHERE subject='문학'")
        self.con.execute("DELETE FROM naesin_official WHERE subject='화학'")      # 새 과목(더해짐)과 바뀐 과목이 함께
        self.con.commit()
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertTrue(any("다른 과목 1개" in w for _, w in rep["held"]))
        self.assertIsNone(self.con.execute("SELECT 1 FROM naesin_official WHERE subject='화학'").fetchone())
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf", replace=True)
        self.assertEqual(rep["replaced"], 1)
        self.assertEqual(self.con.execute("SELECT rank_grade FROM naesin_official WHERE subject='문학'").fetchone()[0], 2)

    def test_not_in_roster_then_make_roster(self):
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertEqual(rep["saved"], 0)
        self.assertTrue(all("명부에 2학년 3반" in w for _, w in rep["held"]))
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf", make_roster=True)
        self.assertEqual(rep["saved"], 2)
        # 1학년(2025) 학번과 2학년(2026) 학번이 같은 학생으로 이어짐
        got = self.con.execute("SELECT school_year, hakbun FROM enrollments WHERE uid=? ORDER BY school_year",
                               (self.uid(),)).fetchall()
        self.assertEqual(got, [(2025, "1511"), (2026, "2307")])

    def test_broken_file_saves_nothing(self):
        self.roster()
        rep = store.import_file(self.con, FIX / "saenggibu_broken.pdf")
        self.assertEqual(rep["saved"], 0)
        self.assertTrue(rep["held"] and "3반 8번" in rep["held"][0][1])

    def test_student_card_prefers_official(self):
        import app
        import naesin_view
        import overview
        self.roster()
        store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        sems = naesin_view.student_naesin(self.con, self.uid())
        self.assertEqual([s["label"] for s in sems], ["고1 1학기", "고1 2학기", "고2 1학기"])
        s1 = sems[0]
        self.assertTrue(s1["official"] and s1["has_final"])
        by = {r["subject"]: r for r in s1["subjects"]}
        self.assertEqual((by["공통국어1"]["grade"], by["공통국어1"]["area"]), (1, "국어"))
        self.assertIsNone(by["체육1"]["grade"])
        # 학점 가중 평균: (4·1 + 4·2 + 4·1 + 3·2 + 4·3 + 4·1) / 23
        self.assertAlmostEqual(s1["weighted_grade"], 38 / 23)
        o = overview.build(self.con, self.uid())
        self.assertEqual((o["table"][0]["areas"]["사회"], o["table"][0]["areas"]["한국사"]), (3, 2))
        # 학년에 2명뿐이면 줄 세우지 않고 석차등급으로 위치를 추정한다(혼자면 '상위 100%'가 되던 문제)
        self.assertTrue(o["pos"]["estimated"])
        self.assertLess(o["pos"]["top"], 34)
        import admissions
        a = admissions.build(o)
        self.assertTrue(a["estimated"] and a["eq"] < 4)
        card = app.view_student(self.con, self.uid(), ADMIN)
        self.assertIn("내신 학년 위치(추정)", card)
        self.assertNotIn("상위 100%", card)
        for part in ("나이스 학생부 값", "공통국어1", "과목평균", "없음(성취도만)", "없음(교양)"):
            self.assertIn(part, card)

    def test_official_replaces_computed_semester(self):
        """같은 학기에 일람표 계산값이 있어도 학생부 값을 쓴다."""
        import naesin_view
        self.roster()
        self.con.execute("INSERT INTO naesin_exams VALUES ('2026-1-고2-학기말', 2026, 1, 2, '학기말', NULL)")
        self.con.execute("INSERT INTO naesin_scores VALUES ('2026-1-고2-학기말', ?, '문학', 4, 55.0)", (self.uid(),))
        self.con.commit()
        store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        s = [x for x in naesin_view.student_naesin(self.con, self.uid()) if x["label"] == "고2 1학기"][0]
        r = {x["subject"]: x for x in s["subjects"]}["문학"]
        self.assertEqual((r["total"], r["grade"], r["achievement"]), (87, 2, "B"))

    def test_texts_are_saved_and_newer_print_wins(self):
        self.roster()
        rep = store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertEqual(rep["texts"], {"new": 1, "none": 1})
        n = lambda: self.con.execute("SELECT COUNT(*), MAX(printed) FROM saenggibu_text WHERE uid=?", (self.uid(),)).fetchone()  # noqa: E731
        self.assertEqual(n(), (8, "2026-12"))
        t = lambda b: [{"grade": 1, "area": "세특", "subject": "문학", "body": b}]  # noqa: E731
        self.assertEqual(store.save_texts(self.con, self.uid(), {"texts": t("옛글"), "printed": (2026, 9)}, 1), "old")
        self.assertEqual(n()[0], 8)
        self.assertEqual(store.save_texts(self.con, self.uid(), {"texts": t("새 글"), "printed": (2027, 1)}, 1), "changed")
        self.assertEqual(n(), (1, "2027-01"))

    def test_analysis_shows_sentences(self):
        import saengtext
        self.roster()
        store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        d = saengtext.build(self.con, self.uid())
        self.assertIn("현수교", [c["word"] for c in d["chain"]])
        self.assertEqual([p["where"] for p in d["plans"]], ["1학년 진로활동"])
        self.assertIn((2, "문학"), d["missing"])
        self.assertNotIn((1, "공통국어2"), d["missing"])              # '공통국어1·공통국어2'로 적힌 세특
        self.assertNotIn((1, "한국사1"), d["missing"])
        self.assertTrue(all(q["text"] for q in d["questions"]))        # 질문마다 근거 문장
        h = saengtext.tab_html(d, self.uid(), "t")
        self.assertNotRegex(h, "합격률|합격 가능|상위 [0-9]")
        self.assertIsNone(saengtext.build(self.con, self.uid("2308")))
        self.assertIn("아직 학생부 글이 없습니다", saengtext.tab_html(None, "x"))

    def test_plan_with_a_result_is_not_listed(self):
        import saengtext
        r = lambda b: [{"grade": 1, "area": "진로", "subject": "", "body": b}]  # noqa: E731
        self.assertEqual(len(saengtext.find_plans(r("물의 성질을 조사하기로 함."))), 1)
        self.assertEqual(saengtext.find_plans(r("물의 성질을 조사하기로 함. 실험하여 끓는점을 측정함.")), [])

    def test_only_counselors_see_texts(self):
        import app
        self.roster()
        store.import_file(self.con, FIX / "saenggibu_sample.pdf")
        self.assertIn("id='sgf'", app.view_student(self.con, self.uid(), ADMIN))
        math = dict(ADMIN, is_admin=0, id=9, assignments=[{"year": 2026, "grade": 2, "class": 3, "kind": "교과", "subject": "수학"}])
        h = app.view_student(self.con, self.uid(), math)
        self.assertNotIn("id='sgf'", h)
        self.assertNotIn("현수교", h)
        self.assertIsNone(app.view_saeng(self.con, math, 2026, 2, 3))

    def test_upload_screen(self):
        import uploads
        self.roster()
        data = (FIX / "saenggibu_sample.pdf").read_bytes()
        out = uploads.handle(self.con, self.d / "t.db", ADMIN, {}, [("2학년3반_학생부.pdf", data)])
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0]["ok"])
        self.assertIn("학교생활기록부", out[0]["title"])
        self.assertIn("새로 저장 2명", out[0]["summary"])
        import app
        page = app.view_upload(ADMIN, out)
        self.assertNotIn("명부에 없는 학생이 있어", page)
        self.assertNotIn("value='1' style='width:auto;margin-top:3px' checked", page)
        out = uploads.handle(store.connect(self.d / "t2.db"), self.d / "t2.db", ADMIN, {}, [("a.pdf", data)])
        page = app.view_upload(ADMIN, out)
        self.assertIn("명부에 없는 학생이 있어", page)
        self.assertIn("checked", page)                         # 다시 올릴 때 바로 켜져 있음
        teacher = dict(ADMIN, is_admin=0)
        self.assertNotIn("make_roster", app.view_upload(teacher, out))


if __name__ == "__main__":
    unittest.main()
