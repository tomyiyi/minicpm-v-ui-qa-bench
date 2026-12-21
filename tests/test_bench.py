import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "eval"))
sys.path.insert(0, str(ROOT / "scripts"))
from generate_synthetic_dataset import generate  # noqa: E402
from run_bench import compute_metrics, extract_json_object  # noqa: E402


class TestUiQaBench(unittest.TestCase):
    def test_extract_json_fence(self):
        obj = extract_json_object('结果：```json\n{"truncated": true, "overlap": false, "has_error_badge": true}\n```')
        self.assertEqual(obj["truncated"], True)
        self.assertEqual(obj["has_error_badge"], True)

    def test_compute_metrics(self):
        recs = [
            {"matched": True, "latency_ms": 100, "expected": {"truncated": True, "overlap": False, "has_error_badge": False}, "pred": {"truncated": True, "overlap": False, "has_error_badge": False}},
            {"matched": False, "latency_ms": 220, "expected": {"truncated": False, "overlap": True, "has_error_badge": True}, "pred": {"truncated": False, "overlap": False, "has_error_badge": True}},
        ]
        m = compute_metrics(recs)
        self.assertEqual(m["total"], 2)
        self.assertEqual(m["exact_match"], 0.5)
        self.assertEqual(m["per_field"]["truncated"]["f1"], 1.0)
        self.assertEqual(m["per_field"]["overlap"]["recall"], 0.0)

    def test_generate_synthetic_dataset(self):
        with tempfile.TemporaryDirectory() as td:
            mp = generate(Path(td))
            lines = [ln for ln in mp.read_text(encoding="utf-8").splitlines() if ln.strip()]
            self.assertEqual(len(lines), 8)
            self.assertTrue((Path(td) / "samples/generated/syn-001.png").is_file())


if __name__ == "__main__":
    unittest.main()
