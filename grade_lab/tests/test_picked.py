"""담은 대학: 날짜별 기록 읽기, 지난 상담과 견주기, 권한. 모두 가상 자료."""
import sqlite3
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import admissions  # noqa: E402
import goals  # noqa: E402
import picked  # noqa: E402
import records  # noqa: E402
import store  # noqa: E402
import test_records  # noqa: E402

KEY = "부산대|교과우수전형|자연과학·공과·간호 등"          # 수학 포함 2개 합 5


def mock(k, label, g):
    return {"exam_id": k, "label": label, "areas": {a: {"grade": g} for a in goals.AREAS}}


class Build(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(":memory:")
        self.con.executescript(store.SCHEMA)
        records.ensure(self.con)
        self.con.execute("INSERT INTO students (uid, name, entry_year, created_at) VALUES ('s1','가상',2025,'')")
        for k, m, d in (("a", 3, "2026-03-24"), ("b", 9, None)):
            self.con.execute("INSERT INTO exams (exam_id, kind, school_year, month, grade, date) VALUES (?,'모의',2026,?,2,?)", (k, m, d))
        self.mocks = [mock("a", "고2 3월", 4), mock("b", "고2 9월", 2)]
        self.adm = admissions.build({"pos": None, "scale": 5, "overall": None, "mocks": self.mocks})

    def tearDown(self):
        self.con.close()

    def put(self, day, univs=None, items=None):
        if univs is not None:
            self.con.execute("INSERT INTO targets (uid, univs, memo, created_at) VALUES ('s1',?,'',?)", ("|".join(univs), day + "T10:00:00"))
        if items is not None:
            import json
            self.con.execute("INSERT INTO goals (uid, items, created_at) VALUES ('s1',?,?)", (json.dumps([{"key": k, "dept": d} for k, d in items]), day + "T10:00:00"))

    def run_(self, counsels=None, today="2026-10-05"):
        return picked.build(self.con, "s1", self.adm, self.mocks, counsels, today)

    def test_since_last_counsel(self):
        self.put("2026-04-10", ["경북대"], [(KEY, "간호학과")])
        self.put("2026-05-02", ["충남대"])
        d = self.run_([{"day": "2026-04-10"}, {"day": "2026-10-05"}, {"day": "2026-11-01"}])     # 오늘과 앞날의 상담은 견주는 날이 아니다
        self.assertEqual((d["base"], d["talk"], d["gone"], d["new"]), ("2026-04-10", True, ["경북대(관심 대학)"], 1))
        r = {x["title"]: x for x in d["rows"]}
        self.assertTrue(r["충남대"]["new"])
        self.assertIsNone(r["충남대"]["was"])
        g = r["부산대 간호학과"]
        self.assertEqual((g["since"], g["was"], g["now"], g["move"]), ("2026-04-10", "3등급 더 올리면 맞춤", "맞춤", 1))
        self.assertEqual((d["prev"], d["last"]), ("고2 3월", "고2 9월"))

    def test_same_mock_is_not_compared(self):
        self.put("2026-10-01", ["부산대"])
        d = self.run_([{"day": "2026-10-01"}])
        self.assertIsNone(d["rows"][0]["was"])
        self.assertIn("달라진 것이 없습니다", picked.html_(d, "2026"))

    def test_day_state_and_repick(self):
        self.put("2026-04-01", ["부산대"])
        self.put("2026-04-01", ["부산대", "경북대"])
        self.put("2026-04-01", ["부산대"])                      # 그날 잘못 눌렀다가 뺀 것은 기록에 나오지 않는다
        self.put("2026-05-01", [])
        self.put("2026-06-01", ["부산대"])
        d = self.run_()
        self.assertEqual(d["rows"][0]["since"], "2026-06-01")
        self.assertEqual(len(d["log"]), 3)
        self.assertNotIn("경북대", picked.html_(d))
        self.assertEqual((d["base"], d["talk"]), ("2026-06-01", False))      # 상담 기록이 없으면 지난번에 고친 날

    def test_first_day_and_empty(self):
        self.assertIn("아직 담은 대학이 없습니다", picked.html_(self.run_()))
        self.put("2026-10-05", ["부산대"], [("부산대|없어진전형|전체", "<b>")])
        d = self.run_()
        self.assertEqual((d["base"], d["new"]), (None, 0))
        self.assertEqual([r["title"] for r in d["rows"]], ["부산대 <b>", "부산대"])      # 전형을 먼저, 그 대학을 다음에
        self.assertEqual(d["rows"][0]["now"], "올해 전형 자료에 없음")
        self.assertNotIn("<b>학", picked.html_(d))
        self.assertIn("&lt;b&gt;", picked.html_(d))


class Web(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(test_records.Server.setUpClass.__func__), classmethod(test_records.Server.tearDownClass.__func__)
    raw, login_as = classmethod(test_records.Server.raw.__func__), classmethod(test_records.Server.login_as.__func__)
    post, get, count = test_records.Server.post, test_records.Server.get, test_records.Server.count

    def test_counsel_day_hidden_from_other_teachers(self):
        self.assertEqual(self.post(self.hr, "/goal/add", {"uid": self.uid, "key": KEY, "dept": "간호학과"})[0], 303)
        con = sqlite3.connect(self.db)
        con.execute("UPDATE goals SET created_at='2026-04-01T10:00:00'")
        con.execute("INSERT INTO counsels (uid, day, target, method, topic, content, created_at, updated_at) VALUES (?,'2026-04-17','학생','대면','진학','비밀','','')", (self.uid,))
        con.commit()
        con.close()
        mine, other = self.get(self.hr, f"/student?uid={self.uid}")[1], self.get(self.math, f"/student?uid={self.uid}")[1]
        card = lambda h: h.split("id='picked'")[1].split("id='goals'")[0]  # noqa: E731
        self.assertIn("지난 상담", card(mine))
        self.assertIn("4월 17일", card(mine))
        self.assertIn("부산대 간호학과", card(other))
        self.assertNotIn("지난 상담", card(other))
        self.assertNotIn("4월 17일", card(other))

    def test_basket_saves_at_once(self):
        """관심 칸을 누르면 화면을 새로 열지 않고 카드와 바구니만 돌려받는다."""
        f = {"uid": self.uid, "univ": "경북대", "memo": "간호", "quick": "1"}
        code, h = self.post(self.hr, "/target", f)[:2]
        self.assertEqual(code, 200)
        self.assertIn("data-un='경북대'", h)
        self.assertIn("id='picked'", h)
        self.assertNotIn("<html", h)
        page = self.get(self.math, f"/student?uid={self.uid}")[1]
        dock = page.split("id='dock'")[1].split("<script>")[0]
        self.assertIn("경북대", dock)
        self.assertNotIn("빼기", dock)                               # 다른 선생님은 보기만 한다
        self.assertEqual(self.post(self.math, "/target", f)[0], 403)
        h = self.post(self.hr, "/target", {k: v for k, v in f.items() if k != "univ"})[1]
        self.assertNotIn("data-un=", h)

    def test_tells_why_others_cannot_pick(self):
        con = sqlite3.connect(self.db)
        con.execute("DELETE FROM goals")
        con.execute("DELETE FROM targets")
        con.commit()
        con.close()
        why = "지금 담임 선생님만"
        h = {k: self.get(w, f"/student?uid={self.uid}")[1].split("id='picked'")[1].split("id='dock'")[0] for k, w in (("hr", self.hr), ("math", self.math), ("boss", self.boss))}
        self.assertNotIn(why, h["hr"])
        self.assertIn(why, h["math"])
        self.assertNotIn("/admin", h["math"])
        self.assertIn("href='/admin'", h["boss"])

    def test_brief_shows_what_was_picked_by_last_counsel(self):
        import brief
        d = {"base": "2026-05-20", "talk": True, "prev": "고2 3월", "last": "고2 10월", "gone": ["경북대(관심 대학)"], "rows": [
            {"title": "부산대", "sub": "관심 대학", "new": False, "move": 0, "was": "맞춤", "now": "맞춤"},
            {"title": "경희대<b>", "sub": "관심 대학", "new": True, "move": 0, "was": None, "now": "수능 최저 없음"},
            {"title": "충남대", "sub": "관심 대학", "new": False, "move": 1, "was": "최저 기준 2개 모두 못 맞춤 · 가장 가까운 것 4등급 모자람", "now": "최저 기준 2개 중 1개 맞춤"}]}
        t, h = brief.had_table(d)
        self.assertEqual(t, "지난 상담까지 담은 대학 · 5월 20일 뒤 달라진 점")
        self.assertLess(h.index("충남대"), h.index("경희대"))                 # 달라진 것부터
        for s in ("4등급 모자람", "2개 중 1개 맞춤", "가까워짐", "새로 담음", "그대로", "경북대(관심 대학)", "경희대&lt;b&gt;"):
            self.assertIn(s, h)
        many = brief.had_table(dict(d, rows=d["rows"] * 4))[1]
        self.assertEqual(many.count("<tr"), 1 + brief.HELD)                      # 많아도 줄 수는 그대로
        self.assertIn("그 밖에 9개", many)
        self.assertNotIn("고2 3월", brief.had_table(dict(d, prev=None))[1])        # 그사이 새 모의가 없으면 견주지 않는다

    def test_brief_lists_only_nearest_rule(self):
        """기준이 열 개가 넘는 대학을 담아도 상담 한 장이 두 장이 되지 않게 전형마다 기준 하나만 적는다."""
        self.assertEqual(self.post(self.hr, "/target", {"uid": self.uid, "univ": "경상국립대", "memo": ""})[0], 303)
        con = sqlite3.connect(self.db)
        con.execute("DELETE FROM goals")
        con.commit()
        con.close()
        h = self.get(self.hr, f"/brief?uid={self.uid}")[1]
        self.assertIn("경상국립대", h)
        self.assertRegex(h, r"\(외 \d+개\)")


if __name__ == "__main__":
    unittest.main()
