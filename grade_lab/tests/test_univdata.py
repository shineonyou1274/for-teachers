"""대입 자료: 엑셀 읽기, 학교 이름 묶기, 올리기 권한, 화면. 숫자와 전형은 모두 지어낸 것."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent))
import univdata  # noqa: E402
import store  # noqa: E402
import test_records  # noqa: E402
import uploads  # noqa: E402

SHEETS = {
    "정시 모집인원": [("지역", "대학", "2028 합계", "비고", "출처"), ("서울", "서울대", 11, "", "모집요강 3쪽"), ("강원", "강원대(춘천)", "22", "<b>x</b> =1+1", ""),
                ("강원", "강원대(삼척)", "33", "", ""), ("세종", "고려대(세종)", "44", "", ""), ("", "합계", "110", "", ""), ("서울", "", "5", "", "")],
    "농어촌": [("지역", "대학", "표", "인원"), ("강원", "강원대(춘천)", "의예 수시", "5"), ("", "없는대", "의예 수시", "1")],
    "메모": [("그냥 글",)],
}


def bundle(path, sheets=SHEETS):
    path.write_bytes(univdata.write_xlsx(sheets))
    return path


class Data(unittest.TestCase):
    def test_initial_and_panes(self):
        self.assertEqual([univdata.initial(x) for x in ("가천대", "꽃동네대", "한양대", "KAIST")], ["ㄱ", "ㄱ", "ㅎ", "A~Z"])
        self.assertTrue(all(univdata.initial(n) in (*univdata.INITIALS, "A~Z") for n, _, _ in univdata.univs()))
        areas, names = univdata.panes()["교대"]                 # 여러 대학을 묶은 탭은 모든 권역에서 찾아진다
        self.assertIn("진주교대", names)
        self.assertIn("부산·울산·경남", areas)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.db = self.dir / "t.db"
        self.con = store.connect(self.db)
        self.addCleanup(self.con.close)

    def test_names(self):
        for a, b in {"강원대(춘천)": "강원대", "충북대(청주) 약학과": "충북대", "이화여대 약학": "이화여대", "고려대(세종)": "고려대 세종캠퍼스",
                     "한양대(ERICA)": "한양대 ERICA", "한양대 ERICA": "한양대 ERICA", "단국대 천안캠퍼스": "단국대", "한국외국어대(글로벌)": "한국외대"}.items():
            self.assertEqual(univdata.base(a), b)
        self.assertEqual(univdata.area_of("전남 광주"), "호남")
        self.assertEqual(univdata.area_of("경기 광주"), "경기·인천")

    def test_list(self):
        us = univdata.univs()
        self.assertGreater(len(us), 190)
        self.assertEqual(len({n for n, _, _ in us}), len(us))
        self.assertTrue(all(a and set(a) <= set(univdata.AREAS) for _, a, _ in us))
        self.assertTrue(all(univdata.base(n) == n for n, _, _ in us))
        tab = {n: p for n, _, p in us}
        self.assertEqual((tab["서울대"], tab["KAIST"], tab["진주교대"], tab["한국기술교육대"], tab["고려대 세종캠퍼스"]), ("서울대", "과기원·POSTECH", "교대", None, None))
        import admissions
        self.assertEqual({p for p in tab.values() if p}, set(admissions.UNIVS) - {"사관학교"})    

    def test_read(self):
        p = bundle(self.dir / "b.xlsx")
        self.assertTrue(univdata.is_workbook(p))
        res = univdata.read_xlsx(p)
        got = [(r[0], r[1], r[2], r[3], r[7]) for r in res["rows"]]
        self.assertEqual(got, [("정시 모집인원", "", "서울대", "서울대", "모집요강 3쪽"), ("정시 모집인원", "", "강원대", "강원대(춘천)", ""),
                               ("정시 모집인원", "", "강원대", "강원대(삼척)", ""), ("정시 모집인원", "", "고려대 세종캠퍼스", "고려대(세종)", ""),
                               ("농어촌", "의예 수시", "강원대", "강원대(춘천)", ""), ("농어촌", "의예 수시", "없는대", "없는대", "")])
        self.assertEqual(res["rows"][0][5:7], (("2028 합계", "비고"), ("11", "")))
        for w in ("대학 이름이 비어", "'메모' 시트", "없는대"):
            self.assertTrue(any(w in x for x in res["problems"]), w)

    def test_form(self):
        p = self.dir / "f.xlsx"
        p.write_bytes(univdata.form_xlsx())
        self.assertTrue(univdata.is_workbook(p))
        self.assertEqual(univdata.read_xlsx(p), {"rows": [], "problems": []})
        r = uploads.handle(self.con, self.db, {"id": None, "is_admin": 1}, {}, [("f.xlsx", p.read_bytes())])[0]      # 빈 양식은 저장하지 않는다
        self.assertFalse(r["ok"])

    def test_upload_and_view(self):
        z = bundle(self.dir / "b.xlsx").read_bytes()
        self.assertIn("아직 대입 자료를 올리지", univdata.part_html(self.con, "강원대"))
        r = uploads.handle(self.con, self.db, {"id": None, "is_admin": 0}, {}, [("b.xlsx", z)])[0]
        self.assertFalse(r["ok"])
        self.assertEqual(univdata.stat(self.con)["rows"], 0)
        for _ in range(2):                                                      # 다시 올려도 겹치지 않는다
            r = uploads.handle(self.con, self.db, {"id": None, "is_admin": 1}, {}, [("b.xlsx", z)])[0]
            self.assertTrue(r["ok"], r)
        self.assertEqual(univdata.stat(self.con), {"rows": 6, "univs": 4})
        h = univdata.part_html(self.con, "강원대")
        self.assertIn("강원대(삼척)", h)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", h)
        self.assertNotIn("<b>x</b>", h)
        self.assertNotIn("고려대", h)
        self.assertIn("올린 대입 자료에 이 대학이 없습니다", univdata.part_html(self.con, "창신대"))
        self.assertIsNone(univdata.part_html(self.con, "없는대<script>"))
        self.assertIn("강원대(춘천)", univdata.view(self.con, {"sec": "정시"}))
        self.assertNotIn("<script>alert", univdata.view(self.con, {"u": "<script>alert(1)</script>"}))
        self.assertIn("수능 최저, 교과 점수 계산이 아직 없습니다", univdata.full_html(self.con, "강원대"))
        self.assertIn("대학 알아 두기", univdata.full_html(self.con, "동아대"))

    def test_zip(self):
        import zipfile
        md = {"2-4_정시.md": "### 2-10. 인원\n| 지역 | 대학 | 2028 합계 | 쪽수 |\n|---|---|---|---|\n| 강원 | 강원대(춘천) | 22 | 9 |\n|  | 합계 | 22 | 9 |\n",
              "3-1_기회균형.md": "### 4-6. 농어촌 의치약한수계열\n**의예 수시** (1행)\n\n| 지역 | 대학 | 인원(명) |\n|---|---|---|\n| 강원 | 강원대(춘천) | 5 |\n",
              "4-2_4-3_교대_이공계.md": "### KAIST(책 1쪽)\n| 전형 | 인원 |\n|---|---|\n| 일반 | 7명 |\n"}
        p = self.dir / "z.zip"
        with zipfile.ZipFile(p, "w") as z:
            for n, x in md.items():
                z.writestr("단원별/" + n, x)
        boss, t = {"id": None, "is_admin": 1}, {"id": None, "is_admin": 0}
        self.assertFalse(uploads.handle(self.con, self.db, t, {}, [("z.zip", p.read_bytes())])[0]["ok"])
        r = uploads.handle(self.con, self.db, boss, {}, [("z.zip", p.read_bytes())])[0]
        self.assertTrue(r["ok"], r)
        self.assertEqual(r["title"], "대입 자료")
        self.assertEqual([(x["sec"], x["campus"], x["cols"], x["vals"]) for x in univdata.load(self.con)],
                         [("정시 모집인원", "강원대(춘천)", ("2028 합계",), ["22"]), ("농어촌", "강원대(춘천)", ("인원",), ["5"]), ("이공계 특성화대학", "KAIST", ("전형", "인원"), ["일반", "7명"])])
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("a.txt", "x")
        for data in (p.read_bytes(), b"not a zip"):
            self.assertIn("묶음만", uploads.handle(self.con, self.db, boss, {}, [("x.zip", data)])[0]["problems"][0])
        self.assertEqual(univdata.stat(self.con)["rows"], 3)                 # 잘못된 파일은 저장된 자료를 건드리지 않는다


class Web(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(test_records.Server.setUpClass.__func__), classmethod(test_records.Server.tearDownClass.__func__)
    raw, login_as = classmethod(test_records.Server.raw.__func__), classmethod(test_records.Server.login_as.__func__)
    post, get, count = test_records.Server.post, test_records.Server.get, test_records.Server.count

    def test_pages(self):
        h = self.get(self.hr, f"/student?uid={self.uid}")[1]
        self.assertIn("전국 대학", h)
        self.assertNotIn("<button type='button' hidden data-u=", h)            # 처음부터 모두 보인다
        self.assertEqual(h.count("<button type='button' data-u='"), len(univdata.univs()))
        self.assertIn("data-all-univ", h)
        self.assertIn("data-u='창신대'", h)
        self.assertIn("대학 자료", self.get(self.math, "/univ")[1])
        self.assertIn("/form?k=univ", self.get(self.boss, "/upload")[1])
        import http.client
        c = http.client.HTTPConnection("127.0.0.1", self.port)
        c.request("GET", "/form?k=univ", headers={"Cookie": self.math["Cookie"]})
        r = c.getresponse()
        self.assertEqual((r.status, r.read()[:2]), (200, b"PK"))
        c.close()
        st, h = self.get(self.math, "/univ/part?full=1&u=" + quote("창신대"))[:2]
        self.assertEqual(st, 200)
        self.assertIn("창신대", h)
        self.assertNotIn("<html", h)
        self.assertEqual(self.get(self.math, "/univ/part?u=" + quote("없는대"))[0], 404)
        self.assertNotIn("창신대", self.get(None, "/univ/part?u=" + quote("창신대"))[1])


if __name__ == "__main__":
    unittest.main()
