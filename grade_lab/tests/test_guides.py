"""모집요강 보관함: 올리기, 대학 알아보기, 찾기, 고치기·지우기, 권한. 시험용 PDF의 숫자는 지어낸 것."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
import guides  # noqa: E402
import store  # noqa: E402
import test_records  # noqa: E402
import uploads  # noqa: E402

FIX = Path(__file__).parent / "fixtures"
PDF = (FIX / "guide_sample.pdf").read_bytes()
BOSS, T = {"id": None, "is_admin": 1}, {"id": None, "is_admin": 0}


class Data(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "t.db"
        self.con = store.connect(self.db)
        self.addCleanup(self.con.close)

    def up(self, name="요강.pdf", data=PDF, user=BOSS):
        return uploads.handle(self.con, self.db, user, {}, [(name, data)])[0]

    def test_guess(self):
        for name, head, want in (
                ("2028학년도 경상국립대학교 수시모집요강.pdf", "", ("경상국립대", 2028, "수시 모집요강")),
                ("연세대_정시_2027.pdf", "", ("연세대", 2027, "정시 모집요강")),
                ("a.pdf", "2028학년도 한국과학기술원 모집요강", ("KAIST", 2028, "모집요강")),
                ("b.pdf", "2028 학년도 이화여자대학교 대학입학전형 시행계획", ("이화여대", 2028, "시행계획")),
                ("c.pdf", "진주교육대학교 정시모집 요강", ("진주교대", None, "정시 모집요강")),
                ("d.pdf", "모집요강", ("", None, "모집요강"))):
            g = guides.guess(name, head)
            self.assertEqual((g["univ"], g["year"], g["kind"]), want, name)

    def test_student_papers_are_not_guides(self):
        for p in FIX.glob("*.pdf"):
            self.assertEqual(guides.is_guide(p, p.name), p.name == "guide_sample.pdf", p.name)
        p = FIX / "saenggibu_sample.pdf"
        self.assertFalse(guides.is_guide(p, "2028 부산대 모집요강.pdf"))       # 이름을 잘못 붙여도 학생부는 보관하지 않는다

    def test_upload_search_edit_remove(self):
        self.assertIn("관리자만", self.up(user=T)["problems"][0])
        self.assertEqual(guides.rows(self.con), [])
        r = self.up()
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["title"], "부산대 수시 모집요강")
        self.assertIn("이미 올린", self.up("다른이름.pdf")["summary"])
        g, = guides.rows(self.con)
        self.assertEqual((g["univ"], g["year"], g["pages"]), ("부산대", 2028, 3))
        self.assertEqual([h["no"] for h in guides.search(self.con, "간호 수능최저")], [2])   # 띄어쓰기가 달라도
        self.assertEqual([h["no"] for h in guides.search(self.con, "100%")], [3])          # %는 글자로 찾는다
        self.assertEqual(guides.search(self.con, "수능최저", "서울대"), [])
        self.assertIn("<mark>", guides.view(self.con, {"q": "수능최저"}))
        self.assertNotIn("<script", guides.view(self.con, {"q": "<script>", "u": "<script>"}, "t", "<script>"))
        self.assertIn("모집요강", guides.univ_html(self.con, "부산대"))
        for bad in (("없는대", "2028", "기타"), ("부산대", "28", "기타"), ("부산대", "", "x")):
            with self.assertRaises(ValueError):
                guides.edit(self.con, g["id"], *bad)
        guides.edit(self.con, g["id"], "국립부경대", "2027", "시행계획")
        self.assertEqual(guides.rows(self.con)[0]["univ"], "국립부경대")
        guides.remove(self.con, g["id"])
        self.assertEqual((guides.rows(self.con), guides.search(self.con, "수능")), ([], []))
        self.assertEqual(list(guides.folder(self.con).glob("*.pdf")), [])


class Web(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(test_records.Server.setUpClass.__func__), classmethod(test_records.Server.tearDownClass.__func__)
    raw, login_as = classmethod(test_records.Server.raw.__func__), classmethod(test_records.Server.login_as.__func__)
    post, get, count = test_records.Server.post, test_records.Server.get, test_records.Server.count

    def test_pages_and_rights(self):
        import http.client
        con = store.connect(self.db)
        gid = guides.add(con, FIX / "guide_sample.pdf", "요강.pdf")["id"]
        con.close()
        h = self.get(self.math, "/guides?q=" + quote("수능최저"))[1]
        self.assertIn("2쪽 열기", h)
        self.assertNotIn("/guides/remove", h)                                 # 관리자가 아니면 고치는 단추가 없다
        self.assertIn("/guides/remove", self.get(self.boss, "/guides")[1])
        self.assertIn("모집요강에서 바로 찾기", self.get(self.math, "/univ/part?u=" + quote("부산대"))[1])
        self.assertEqual(self.get(self.math, "/guides/file?id=999")[0], 404)
        for who, want in ((self.math["Cookie"], True), ("", False)):
            c = http.client.HTTPConnection("127.0.0.1", self.port)
            c.request("GET", f"/guides/file?id={gid}", headers={"Cookie": who})
            r = c.getresponse()
            self.assertEqual(r.read()[:4] == b"%PDF", want)
            c.close()
        self.assertEqual(self.post(self.math, "/guides/remove", {"id": gid})[0], 403)
        self.post(self.boss, "/guides/remove", {"id": gid})
        self.assertNotIn("PDF 열기", self.get(self.math, "/guides")[1])


if __name__ == "__main__":
    unittest.main()
