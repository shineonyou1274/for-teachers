"""학사일정: 연간 계획표 읽기, 다가오는 일정, 올리기 권한. 모두 가상 일정."""
import calendar
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import openpyxl  # noqa: E402

import accounts  # noqa: E402
import schedule  # noqa: E402
import store  # noqa: E402
import uploads  # noqa: E402

WD = "월화수목금토일"


def book(items, wrong=None):
    """2027학년도 열두 달 표. items: {(달, 날): 행사}"""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws["A1"] = "연간 계획표"
    for i in range(12):
        y, m = (2027, 3 + i) if i < 10 else (2028, i - 9)
        c = 1 + i * 2
        ws.cell(3, c, f"{y}년 {m}월")
        for d in range(1, calendar.monthrange(y, m)[1] + 1):
            w = WD[date(y, m, d).weekday()]
            ws.cell(3 + d, c, f"{d}({'월' if (m, d) == wrong else w})")
            if (m, d) in items:
                ws.cell(3 + d, c + 1, items[(m, d)])
    ws.cell(35, 1, "수업\n일수")
    ws.cell(35, 2, "22")
    f = io.BytesIO()
    wb.save(f)
    return f.getvalue()


ITEMS = {(3, 8): "상담 주간(-28)", (3, 24): "1, 2, 3 전국연합\n(어느 교육청)", (4, 28): "1차 정기시험", (4, 29): "1차 정기시험", (4, 30): "1차 정기시험\n귀가일",
         (6, 3): "1, 2년 전국연합(가)\n3년 모의평가", (7, 26): "보충(~8/6)", (10, 8): "1,2년 1차/3년 2차 정기시험/귀가일", (10, 9): "한글날",
         (12, 10): "수능성적통지", (12, 30): "겨울 보충(~1/5)", (1, 3): "정시원서접수(~6)"}


class Read(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.p = Path(self.tmp.name) / "a.xlsx"

    def tearDown(self):
        self.tmp.cleanup()

    def test_reads_plan(self):
        self.p.write_bytes(book(ITEMS))
        self.assertTrue(schedule.is_calendar(self.p))
        r = schedule.read_xlsx(self.p)
        self.assertEqual((r["year"], r["problems"]), (2027, []))
        got = [(e["start"][2:], e["end"][2:], e["text"], e["grades"], e["kind"]) for e in r["events"]]
        self.assertEqual(got, [
            ("27-03-08", "27-03-28", "상담 주간", [], "행사"),
            ("27-03-24", "27-03-24", "전국연합 (어느 교육청)", [], "시험"),
            ("27-04-28", "27-04-30", "1차 정기시험", [], "시험"),
            ("27-04-30", "27-04-30", "귀가일", [], "행사"),
            ("27-06-03", "27-06-03", "전국연합(가)", [1, 2], "시험"),
            ("27-06-03", "27-06-03", "모의평가", [3], "시험"),
            ("27-07-26", "27-08-06", "보충", [], "행사"),
            ("27-10-08", "27-10-08", "1차 정기시험", [1, 2], "시험"),
            ("27-10-08", "27-10-08", "2차 정기시험", [3], "시험"),
            ("27-10-08", "27-10-08", "귀가일", [], "행사"),
            ("27-10-09", "27-10-09", "한글날", [], "휴일"),
            ("27-12-10", "27-12-10", "수능성적통지", [], "입시"),
            ("27-12-30", "28-01-05", "겨울 보충", [], "행사"),
            ("28-01-03", "28-01-06", "정시원서접수", [], "입시")])

    def test_wrong_weekday_is_told(self):
        self.p.write_bytes(book({(3, 2): "입학식"}, wrong=(3, 2)))
        r = schedule.read_xlsx(self.p)
        self.assertEqual(r["events"][0]["start"], "2027-03-02")
        self.assertIn("3월 2일", r["problems"][0])

    def test_other_workbook_is_not_a_plan(self):
        wb = openpyxl.Workbook()
        wb.active.append(["2027년 3월", "2027년 4월", "2027년 5월"])
        wb.active.append([1, 2, 3])
        wb.save(self.p)
        self.assertFalse(schedule.is_calendar(self.p))


class Use(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Path(self.tmp.name) / "t.db"
        self.con = store.connect(self.db)
        self.boss = {"id": accounts.add_user(self.con, "boss", "관리자", "pass-2026-x", is_admin=True), "is_admin": 1, "assignments": []}

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def up(self, user, items=ITEMS):
        return uploads.handle(self.con, self.db, user, {}, [("계획표.xlsx", book(items))])[0]

    def test_only_admin_and_year_is_replaced(self):
        hr = {**self.boss, "is_admin": 0, "assignments": [{"year": 2027, "kind": "담임", "grade": 3, "class": 1, "subject": None}]}
        self.assertFalse(self.up(hr)["ok"])
        self.assertEqual(schedule.load(self.con), {})
        r = self.up(self.boss)
        self.assertTrue(r["ok"], r)
        self.assertIn("일정 14개", r["summary"])
        self.up(self.boss, {(3, 2): "입학식<b>"})
        cal = schedule.load(self.con)
        self.assertEqual([e["text"] for e in cal[2027]], ["입학식<b>"])
        self.assertNotIn("입학식<b>", schedule.page_html(cal, date(2027, 3, 1)))

    def test_upcoming_by_grade(self):
        self.up(self.boss)
        cal = schedule.load(self.con)
        names = lambda day, g: [e["text"] for e in schedule.upcoming(cal, day, lambda y: g, 3)]  # noqa: E731
        self.assertEqual(names(date(2027, 6, 1), {3}), ["모의평가", "보충", "2차 정기시험"])
        self.assertEqual(names(date(2027, 10, 9), set()), ["수능성적통지", "겨울 보충", "정시원서접수"])      # 쉬는 날은 빼고
        h = schedule.soon_html(cal, date(2027, 4, 29), lambda y: set())
        self.assertIn("진행 중", h)
        self.assertIn("다가오는 일정이 없습니다", schedule.soon_html(cal, date(2028, 3, 1), lambda y: set()))
        self.assertIn("id='calm'", schedule.month_html(cal, date(2028, 3, 1)))      # 다가오는 일정이 없어도 달력은 남는다
        self.assertEqual(schedule.soon_html({}, date(2028, 3, 1), lambda y: set()), "")
        self.assertIn("아직 올린 학사일정이 없습니다", schedule.month_html({}, date(2028, 3, 1)))
        self.assertIn("내일", schedule.soon_html(cal, date(2027, 6, 2), lambda y: {3}))

    def test_home_calendar_data(self):
        import html
        import json
        import re
        self.up(self.boss, {(3, 2): "입학식<b>'</script>", (6, 3): "3년 모의평가"})
        cal = schedule.load(self.con)
        h = schedule.month_html(cal, date(2027, 1, 5))
        self.assertNotIn("입학식<b>", h)
        d = json.loads(html.unescape(re.search(r"data-c='([^']*)'", h)[1]))
        self.assertEqual((d["from"], d["to"], d["today"]), ("2027-01", "2028-02", "2027-01-05"))      # 오늘부터 그 학년도 2월까지
        self.assertIn(["2027-06-03", "2027-06-03", "모의평가", "c1", "3학년"], d["ev"])               # 달력에는 모든 학년
        self.assertIn("2027학년도 학사일정", schedule.page_html(cal, date(2026, 12, 28)))     # 아직 시작하지 않은 학년도


if __name__ == "__main__":
    unittest.main()
