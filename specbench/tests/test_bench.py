import contextlib
import io
import json
import os
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

from specbench.__main__ import HERE, main, read_rows
from specbench.scoring import evaluate, valid_record


class BenchTests(unittest.TestCase):
    def test_manual_examples(self):
        cases = read_rows(HERE / "cases.jsonl")
        report = evaluate(list(cases.values()), read_rows(HERE / "example_predictions.jsonl"))
        self.assertEqual((report["valid"], report["exact"], report["cases"]), (11, 7, 12))
        self.assertEqual(report["fields"]["ip"]["predicted"], 3)
        self.assertEqual(report["fields"]["ip"]["correct"], 1)

    def test_missing_response_counts_as_missed_fields(self):
        cases = read_rows(HERE / "cases.jsonl")
        report = evaluate([cases["adapter"]], {})
        self.assertEqual(report["micro"]["expected"], 3)
        self.assertEqual(report["micro"]["recall"], 0)
        self.assertIsNone(report["micro"]["precision"])

    def test_bool_and_nan_are_not_measurements(self):
        ref = read_rows(HERE / "cases.jsonl")["adapter"]["expected"]
        for value in (True, float("nan"), "24"):
            with self.subTest(value=value):
                self.assertFalse(valid_record({**ref, "supply_v": value}))

    def test_record_and_replay_use_the_same_scores(self):
        case = read_rows(HERE / "cases.jsonl")["adapter"]
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
                self.send_response(200)
                self.end_headers()
                choice = {"message": {"content": json.dumps(case["expected"])}}
                self.wfile.write(json.dumps({"choices": [choice]}).encode())

            def log_message(self, *args):
                pass

        with tempfile.TemporaryDirectory() as folder, HTTPServer(("127.0.0.1", 0), Handler) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                cases = Path(folder, "cases.jsonl")
                cases.write_text(json.dumps(case), encoding="utf-8")
                record = Path(folder, "run.jsonl")
                output = io.StringIO()
                url = f"http://127.0.0.1:{server.server_port}/v1/chat/completions"
                with patch.dict(os.environ, {"LLM_API_KEY": ""}), contextlib.redirect_stdout(output):
                    self.assertEqual(main(["--cases", str(cases), "--endpoint", url, "--model", "stub",
                                           "--record", str(record)]), 0)
                replay = io.StringIO()
                with contextlib.redirect_stdout(replay):
                    self.assertEqual(main(["--cases", str(cases), "--replay", str(record)]), 0)
                self.assertEqual(replay.getvalue(), output.getvalue())
                self.assertEqual(requests[0]["messages"][-1]["content"], case["text"])
            finally:
                server.shutdown()
                thread.join()
