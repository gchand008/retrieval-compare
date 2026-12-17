import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from retrieval_compare import compare, load_trec


class RelevantChangesTests(unittest.TestCase):
    def test_reported_fixture_and_compatibility(self):
        data = {"judgments": {"q": ["a", "b"]}, "baseline": {"q": ["a"]}, "candidate": {"q": ["b"]}}
        plain = compare(data, 1)
        row = plain["per_query"]["q"]
        metrics = {"recall": 0.5, "reciprocal_rank": 1.0, "ndcg": 1.0}
        self.assertEqual(row, {"baseline": metrics, "candidate": metrics, "delta": dict.fromkeys(metrics, 0)})
        report = compare(data, 1, relevant_changes=True)
        totals = report.pop("relevant_document_changes")
        counts = {"lost": 1, "gained": 1, "retained": 0}
        self.assertEqual(totals, {"counts": counts})
        self.assertEqual(report["per_query"]["q"].pop("relevant_document_changes"), {"counts": counts})
        self.assertEqual(report, plain)
        with_ids = compare(data, 1, relevant_changes=True, include_document_ids=True)
        self.assertEqual(with_ids["per_query"]["q"]["relevant_document_changes"]["document_ids"],
                         {"lost": ["a"], "gained": ["b"], "retained": []})

    def test_cutoff_grades_missing_queries_and_irrelevant_substitution(self):
        data = {
            "judgments": {"keep": {"a": 2, "b": 3, "zero": 0}, "loss": ["a"], "gain": ["b"]},
            "baseline": {"keep": ["zero", "a", "b"], "loss": ["a"]},
            "candidate": {"keep": ["unjudged", "a", "b"], "gain": ["b"]},
        }
        report = compare(data, 2, relevant_changes=True, include_document_ids=True)
        rows = report["per_query"]
        for query, counts in {"keep": (0, 0, 1), "loss": (1, 0, 0), "gain": (0, 1, 0)}.items():
            diagnostic = rows[query]["relevant_document_changes"]
            self.assertEqual(diagnostic["counts"], dict(zip(("lost", "gained", "retained"), counts)))
        self.assertEqual(rows["keep"]["relevant_document_changes"]["document_ids"],
                         {"lost": [], "gained": [], "retained": ["a"]})
        self.assertEqual(report["relevant_document_changes"], {"counts": {"lost": 1, "gained": 1, "retained": 1}})

    def test_trec_ties_follow_existing_ranking(self):
        with tempfile.TemporaryDirectory() as directory:
            qrels, baseline, candidate = (Path(directory) / name for name in ("qrels", "base", "candidate"))
            qrels.write_text("q 0 a 1\nq 0 b 1\n")
            baseline.write_text("q Q0 b 1 5 base\nq Q0 a 2 5 base\n")
            candidate.write_text("q Q0 b 1 5 candidate\n")
            data = load_trec(qrels, (baseline, candidate))
            report = compare(data, 1, relevant_changes=True, include_document_ids=True)
            self.assertEqual(report["per_query"]["q"]["relevant_document_changes"]["document_ids"]["lost"], ["a"])

    def test_cli_opt_in_and_exit_codes(self):
        script = Path(__file__).with_name("retrieval_compare.py")
        fixture = Path(__file__).with_name("examples") / "relevant-document-swap.json"
        for path, status in ((fixture, 0), (script.with_name("example.json"), 1)):
            for flags in ((), ("--relevant-changes",), ("--relevant-changes", "--include-document-ids")):
                completed = subprocess.run([sys.executable, script, path, "--k", "1", "--max-query-drop", "0", *flags],
                                           capture_output=True, text=True)
                self.assertEqual(completed.returncode, status, completed.stderr)
                report = json.loads(completed.stdout)
                self.assertEqual("relevant_document_changes" in report, bool(flags))
                self.assertEqual("document_ids" in completed.stdout, len(flags) == 2)
        invalid = subprocess.run([sys.executable, script, fixture, "--include-document-ids"],
                                 capture_output=True, text=True)
        self.assertEqual(invalid.returncode, 2)
