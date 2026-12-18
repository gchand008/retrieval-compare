"""Exercise the tutorial from a source checkout without logging report contents."""
import json
import math
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def check(label, expected, *args):
    result = subprocess.run([sys.executable, "-m", "retrieval_compare", *args],
                            cwd=ROOT, capture_output=True, text=True)
    if result.returncode != expected:
        raise RuntimeError(f"{label}: expected {expected}, got {result.returncode}")
    print(f"{label}: exit {expected}")
    return json.loads(result.stdout)


def verify():
    base = "examples/ci/baseline.run"
    new = "examples/ci/candidate.run"

    def trec(a, b):
        return ["--qrels", "examples/ci/qrels.txt", "--baseline", a, "--candidate", b,
                "--k", "2", "--max-drop", "0.05", "--relevant-changes"]

    limit = ["--max-query-drop", "0.20"]
    forward = trec(base, new)
    report = check("aggregate only", 0, *forward)
    expected = {"recall": 1 / 3, "reciprocal_rank": 1 / 6, "ndcg": 1 / (3 * math.log2(3))}
    for metric, delta in expected.items():
        assert math.isclose(report["summary"][metric]["delta"], delta)
    blocked = check("query gate", 1, *forward, *limit)
    assert blocked["regressions"] == []
    assert sorted((r["query"], r["metric"], r["delta"]) for r in blocked["query_regressions"]) == [
        ("returns", m, -1.0) for m in sorted(expected)]
    reverse = check("aggregate breach", 1, *trec(new, base))
    assert sorted(reverse["regressions"]) == sorted(expected)
    clean = check("unchanged control", 0, *trec(base, base), *limit)
    assert not clean["regressions"] and not clean["query_regressions"]
    args = ["examples/relevant-document-swap.json", "--k", "1", "--relevant-changes",
            "--max-drop", "0", "--max-query-drop", "0"]
    for expose in (False, True):
        report = check("explicit IDs" if expose else "counts only", 0, *args,
                       *(["--include-document-ids"] if expose else []))
        assert all(m["delta"] == 0 for m in report["summary"].values())
        change = report["per_query"]["q"]["relevant_document_changes"]
        assert change["counts"] == {"lost": 1, "gained": 1, "retained": 0}
        if expose:
            assert change["document_ids"] == {"lost": ["a"], "gained": ["b"], "retained": []}
        else:
            assert "document_ids" not in change


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    verify()
