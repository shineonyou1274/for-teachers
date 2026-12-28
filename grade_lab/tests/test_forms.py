"""빈 양식과 처음 설정: 양식을 그대로 채우면 앱이 읽는지. 학생 자료는 모두 가상."""
from __future__ import annotations

import io
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
import alumni  # noqa: E402
import courses  # noqa: E402
import forms  # noqa: E402
import mocksheet  # noqa: E402
import test_records  # noqa: E402
import updater  # noqa: E402
import uploads  # noqa: E402
import store  # noqa: E402


class Forms(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def fill(self, kind, sheet, *rows):
        wb = openpyxl.load_workbook(io.BytesIO(forms.xlsx(kind)))
        for r in rows:
            wb[sheet].append(r)
        p = self.dir / "2027년 6월 모의고사.xlsx"
        wb.save(p)
        return p

    def test_mock(self):
        p = self.fill("mock", "2학년 data", [1, 3, "가상일", 40, 2, 88, 125, 93, 2, 76, 130, 90, 2, 91, 1, 40, 60, 80, 3, 38, 58, 75, 3])
        res = mocksheet.read_xlsx(p)
        self.assertEqual((res["exam"], len(res["sheets"]), res["problems"]), ({"year": 2027, "month": 6}, 1, []))
        st = res["sheets"][0]["students"][0]
        self.assertEqual(set(st["areas"]), {"한국사", "국어", "수학", "영어", "사회", "과학"})
        self.assertEqual((st["areas"]["국어"]["percentile"], st["areas"]["영어"]["grade"]), (93, 1))
        con = store.connect(self.dir / "t.db")
        self.addCleanup(con.close)
        r = uploads.handle(con, self.dir / "t.db", {"id": None, "is_admin": 1}, {"make_roster": "1"}, [(p.name, p.read_bytes())])
        self.assertEqual([x["ok"] for x in r], [True])
        r = uploads.handle(con, self.dir / "t.db", {"id": None, "is_admin": 1}, {}, [("모의고사_양식.xlsx", forms.xlsx("mock"))])
        self.assertFalse(any(x["ok"] for x in r))

    def test_reference(self):
        p = self.fill("alumni", "선배 대입 기록", ["2026-001", 2026, "", 2.1, "", "수시", "부산대", "간호학과", "교과", "합격"])
        self.assertTrue(alumni.is_alumni_workbook(p))
        self.assertEqual([(r["univ"], r["outcome"]) for r in alumni.read_xlsx(p)["rows"]], [("부산대", "합격")])
        p = self.fill("course", courses.SHEET, ["부산대", "간호학과", "자연", "생명과학", "화학", ""])
        self.assertTrue(courses.is_course_workbook(p))
        self.assertEqual(len(courses.read_xlsx(p)["rows"]), 1)

    def test_tidy(self):
        (self.dir / "grade_lab").mkdir()
        old, keep = self.dir / "grade_lab" / "guide119.py", self.dir / "grade_lab" / "app.py"
        old.write_text("x")
        keep.write_text("x")
        self.assertEqual(updater.tidy(self.dir), ["grade_lab/guide119.py"])
        self.assertTrue(keep.exists() and not old.exists())


class NewYear(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.con = store.connect(Path(self.tmp.name) / "school.db")
        self.addCleanup(self.con.close)
        import accounts
        accounts.ensure(self.con)

    def state(self, y=2027):
        return [s["state"] for s in forms.year_steps(self.con, y)]

    def test_year(self):
        d = forms.date
        self.assertEqual([forms.new_year(d(2026, 10, 1)), forms.new_year(d(2026, 11, 1)), forms.new_year(d(2027, 2, 1)), forms.new_year(d(2027, 3, 2))], [2026, 2027, 2027, 2027])

    def test_steps_follow_the_data(self):
        self.assertEqual(forms.year_left(self.con, forms.date(2027, 2, 1))[1], 0)          # 처음 쓰는 학교에는 알리지 않는다
        store.import_roster(self.con, 2026, [{"hakbun": "2101", "name": "가상일"}])
        self.assertEqual(self.state(), ["todo", "look", "todo", "wait", "wait", "wait", "todo", "look"])
        store.import_roster(self.con, 2027, [{"hakbun": "3201", "name": "가상일"}, {"hakbun": "3202", "name": "가상이"}])
        st = forms.year_steps(self.con, 2027)
        self.assertEqual([s["state"] for s in st][2:5], ["done", "todo", "todo"])          # 가상이는 작년 명부에 없다
        self.assertIn("3-2", st[4]["have"])
        self.con.execute("INSERT INTO users (login, name, pw_hash, created_at) VALUES ('a','가상교사','x','x')")
        self.con.execute("INSERT INTO assignments (user_id, school_year, kind, grade, class) VALUES (1, 2027, '담임', 3, 2)")
        self.assertEqual(self.state()[4:6], ["done", "done"])
        self.assertGreater(forms.year_left(self.con, forms.date(2027, 3, 5))[1], 0)
        self.assertEqual(forms.year_left(self.con, forms.date(2027, 6, 5))[1], 0)


class Web(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(test_records.Server.setUpClass.__func__), classmethod(test_records.Server.tearDownClass.__func__)
    raw, login_as = classmethod(test_records.Server.raw.__func__), classmethod(test_records.Server.login_as.__func__)
    post, get, count = test_records.Server.post, test_records.Server.get, test_records.Server.count

    def test_setup(self):
        self.assertIn("꼭 할 일이", self.get(self.boss, "/")[1])                # 학교 이름을 아직 정하지 않았다
        h = self.get(self.boss, "/admin/setup")[1]
        self.assertIn("학교 이름 정하기", h)
        self.assertIn("✓ 마침", h)
        self.assertNotIn("처음 설정", self.get(self.math, "/")[1])
        self.assertEqual(self.get(self.math, "/admin/setup")[0], 403)
        up = self.get(self.boss, "/upload")[1]
        self.assertIn("2028 부산대 수시 모집요강.pdf", up)          # 파일 이름 안내
        for w in ("리로스쿨", "univ" + "_master", "지식" + "베이스"):
            self.assertNotIn(w, up)
        for k in forms.FILES:
            self.assertIn(f"/form?k={k}", up)
        self.assertEqual(self.get(self.math, "/form?k=x")[0], 404)

    def test_new_year_page(self):
        h = self.get(self.boss, "/admin/newyear?y=2027")[1]
        self.assertIn("2027학년도 새 학년 준비", h)
        self.assertIn("앞의 일을 먼저", h)                    # 명부가 없으면 담임을 정할 수 없다
        self.assertEqual(self.get(self.math, "/admin/newyear")[0], 403)


if __name__ == "__main__":
    unittest.main()
