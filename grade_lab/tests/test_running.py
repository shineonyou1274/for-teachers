"""이미 켜져 있는지 확인하기: 같은 자료면 그 화면을 열고, 옛 판이면 닫으라고 알린다."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent))
import accounts  # noqa: E402
import app  # noqa: E402
import running  # noqa: E402
import store  # noqa: E402


def other(login_html, hello=None):
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            body = login_html if self.path == "/login" else hello
            self.send_response(200 if body else 303)
            self.end_headers()
            self.wfile.write((body or "").encode())

        def log_message(self, *a):
            pass
    return H


class Running(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "t.db"
        con = store.connect(self.db)
        accounts.add_user(con, "boss", "관리자", "pass-1234-x", is_admin=True)
        con.close()
        old = running.ME
        self.addCleanup(lambda: setattr(running, "ME", old))

    def serve(self, handler):
        srv = app.Server(("127.0.0.1", 0), handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        return srv.server_address[1]

    def launch(self, port, *args):
        """main을 부른다. 새로 켜려고 하면 'start'."""
        out = io.StringIO()
        with mock.patch.object(app.webbrowser, "open") as br, mock.patch.object(app, "open_server", side_effect=OSError("start")), \
                mock.patch.object(running.find, "__defaults__", (port, 1)), contextlib.redirect_stdout(out):
            code = app.main(["--db", str(self.db), "--port", str(port), *args])
        return code, br.call_args[0][0] if br.called else None, out.getvalue()

    def test_same_program_opens_the_running_one(self):
        port = self.serve(app.make_handler(str(self.db)))
        self.assertEqual(running._get(port, "/hello")[0], 404)
        running.ME = running.describe(self.db)
        self.assertEqual(running.ask(port)["db"], running.db_mark(self.db))
        self.assertNotIn(str(self.db), running._get(port, "/hello")[1].decode())       # 자료 위치는 알리지 않는다
        code, opened, text = self.launch(port)
        self.assertEqual((code, opened), (0, f"http://127.0.0.1:{port}/"))
        self.assertIn("이미 켜져 있어", text)

    def test_decide(self):
        me = {"db": "a", "code": "new", "shared": False}
        r = {"db": "a", "code": "new", "shared": False, "port": 1}
        d = lambda m, *o: running.decide({**me, **m}, [{**r, **x} for x in o])[0]  # noqa: E731
        self.assertEqual(d({}), "start")
        self.assertEqual(d({}, {"db": "b"}), "start")                       # 연습용이 켜져 있어도 실제 자료는 따로 켠다
        self.assertEqual(d({}, {"shared": True}), "open")
        self.assertEqual(d({"shared": True}, {}), "share")
        self.assertEqual(d({}, {"code": "x"}), "old")
        self.assertEqual(d({}, {"db": "", "code": ""}), "old")              # 이 기능이 없던 판
        self.assertEqual(d({}, {"db": "", "code": ""}, {}), "open")

    def test_old_and_strangers(self):
        port = self.serve(other("<title>성적 상담실</title><input name='password'>"))
        self.assertEqual(running.ask(port)["code"], "")
        code, opened, text = self.launch(port)
        self.assertEqual((code, opened), (1, None))
        self.assertIn("옛 판이 켜져", text)
        for h in (other("<h1>다른 프로그램</h1>"), other("x", json.dumps([1])), other("x", "{")):
            self.assertIsNone(running.ask(self.serve(h)))

    def test_code_mark_follows_files(self):
        d = Path(self.tmp.name)
        (d / "a.py").write_text("1")
        a = running.code_mark(d)
        (d / "a.py").write_text("2")
        self.assertNotEqual(a, running.code_mark(d))


if __name__ == "__main__":
    unittest.main()
