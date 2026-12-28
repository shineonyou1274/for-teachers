"""올린 파일을 뒤에서 읽기: 다른 화면으로 가도 계속 읽고, 결과는 올린 선생님만 본다."""
import json
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import saenggibu  # noqa: E402
import test_records  # noqa: E402
import upjob  # noqa: E402

PDF = ROOT / "tests" / "fixtures" / "saenggibu_sample.pdf"


class Pages(unittest.TestCase):
    def test_helpers_read_the_same(self):
        seen = []
        one = saenggibu.read_pdf(PDF, helpers=1)
        self.assertEqual(saenggibu.read_pdf(PDF, lambda a, b: seen.append((a, b)), helpers=3), one)
        n = seen[0][1]
        self.assertEqual(seen, [(i, n) for i in range(n + 1)])

    def test_when_helpers_fail_it_reads_alone(self):
        one = saenggibu.read_pdf(PDF, helpers=1)
        with mock.patch.object(saenggibu.sys, "executable", "/없는/python"):
            self.assertEqual(saenggibu.read_pdf(PDF, helpers=2), one)
        with mock.patch.object(saenggibu, "__file__", str(ROOT / "없는파일.py")):        # 켜지자마자 꺼지는 일꾼
            self.assertEqual(saenggibu.read_pdf(PDF, helpers=2), one)


class Web(unittest.TestCase):
    setUpClass, tearDownClass = classmethod(test_records.Server.setUpClass.__func__), classmethod(test_records.Server.tearDownClass.__func__)
    raw, login_as = classmethod(test_records.Server.raw.__func__), classmethod(test_records.Server.login_as.__func__)
    post, get, upload = test_records.Server.post, test_records.Server.get, test_records.Server.upload

    def setUp(self):
        upjob._jobs.clear()

    def test_reads_on_while_the_teacher_looks_elsewhere(self):
        go, real = threading.Event(), upjob.uploads.handle

        def slow(con, db, user, fields, files, step=None):
            step(file=1)
            step(page=3, pages=12)
            go.wait(20)
            return real(con, db, user, fields, files, step)

        self.addCleanup(go.set)
        with mock.patch.object(upjob.uploads, "handle", slow), mock.patch.object(upjob, "WAIT", 0.3):
            self.assertEqual(self.upload(self.boss, [("아무 이름.pdf", PDF.read_bytes())])[0], 303)
            self.assertIn("12쪽 가운데 3쪽", self.get(self.boss, "/upload/now")[1])
            self.assertIn("자료 읽는 중 25%", self.get(self.boss, "/classes")[1])
            self.assertEqual(json.loads(self.get(self.boss, "/upload/status")[1])["percent"], 25)
            self.assertNotIn("id='upchip'", self.get(self.hr, "/classes")[1])            # 다른 선생님에게는 보이지 않는다
            self.assertEqual(json.loads(self.get(self.hr, "/upload/status")[1])["state"], "없음")
            st, h = self.upload(self.boss, [("또.pdf", b"x")])
            self.assertEqual(st, 409)
            self.assertIn("아직 읽고 있습니다", h)
            go.set()
            job = next(iter(upjob._jobs.values()))
            self.assertTrue(job.over.wait(60))
        self.assertIn("결과 보기", self.get(self.boss, "/classes")[1])
        h = self.get(self.boss, "/upload/now")[1]
        self.assertIn("올린 결과", h)
        self.assertIn("아무 이름.pdf", h)
        self.assertNotIn("id='upchip'", self.get(self.boss, "/classes")[1])               # 결과를 보면 표시가 사라진다

    def test_a_crash_is_reported(self):
        with mock.patch.object(upjob.uploads, "handle", side_effect=RuntimeError("x")):
            self.assertIn("끝까지 읽지 못했습니다", self.upload(self.hr, [("a.pdf", b"x")])[1])


if __name__ == "__main__":
    unittest.main()
