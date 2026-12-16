import unittest
import tempfile
import subprocess
import sys
from pathlib import Path
from retrieval_compare import compare, evaluate, load_trec


class RetrievalTests(unittest.TestCase):
    def test_known_ranks(self):
        result = evaluate({'q': ['a', 'b']}, {'q': ['x', 'a', 'b']}, 2)['q']
        self.assertEqual(result['recall'], 0.5)
        self.assertEqual(result['reciprocal_rank'], 0.5)
        self.assertAlmostEqual(result['ndcg'], 0.3868528072)

    def test_missing_query_counts_as_miss(self):
        self.assertEqual(evaluate({'q': ['a']}, {}, 1)['q']['recall'], 0)

    def test_duplicate_and_unknown_rejected(self):
        with self.assertRaises(ValueError):
            evaluate({'q': ['a']}, {'q': ['a', 'a']}, 2)
        with self.assertRaises(ValueError):
            evaluate({'q': ['a']}, {'other': []}, 2)

    def test_paired_comparison(self):
        result = compare({'judgments': {'q': ['a']}, 'baseline': {'q': ['x', 'a']}, 'candidate': {'q': ['a']}}, 2)
        self.assertEqual(result['summary']['reciprocal_rank']['delta'], 0.5)
        self.assertEqual(result['changes']['reciprocal_rank']['improved'], ['q'])
        self.assertEqual(result['changes']['reciprocal_rank']['regressed'], [])

    def test_empty_and_bad_k(self):
        with self.assertRaises(ValueError):
            evaluate({}, {}, 1)
        with self.assertRaises(ValueError):
            evaluate({'q': ['a']}, {}, 0)

    def test_graded_ndcg_and_zero_judgments(self):
        result = evaluate({'q': {'a': 3, 'b': 1}, 'none': {'a': 0}}, {'q': ['b', 'a']}, 2)
        self.assertAlmostEqual(result['q']['ndcg'], (1 + 3 / 1.584962500721156) / (3 + 1 / 1.584962500721156))
        self.assertEqual(result['none']['ndcg'], 0)

    def test_trec_ties_and_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/'qrels').write_text('q 0 a 2\nq 0 b 0\n', encoding='utf-8')
            (p/'run').write_text('q Q0 b 1 1.0 run\nq Q0 a 2 1.0 run\n', encoding='utf-8')
            parsed = load_trec(p/'qrels', (p/'run', p/'run'))
            self.assertEqual(parsed['baseline']['q'], ['a', 'b'])
            (p/'run').write_text('q Q0 a 1 1.0 run\nq Q0 a 2 0.5 run\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                load_trec(p/'qrels', (p/'run', p/'run'))

    def test_cutoff_and_empty_run(self):
        result = evaluate({'q': {'a': 3}}, {'q': ['x', 'a']}, 1)
        self.assertEqual(result['q']['recall'], 0)
        self.assertEqual(evaluate({'q': {'a': 3}}, {}, 1)['q']['ndcg'], 0)

    def test_ci_threshold_exit(self):
        example = Path(__file__).with_name('example.json')
        script = Path(__file__).with_name('retrieval_compare.py')
        failed = subprocess.run([sys.executable, str(script), str(example), '--k', '2', '--max-drop', '0.05'], capture_output=True, text=True)
        self.assertEqual(failed.returncode, 1)
        self.assertIn('"ndcg"', failed.stdout)
        passed = subprocess.run([sys.executable, str(script), str(example), '--k', '2', '--max-drop', '0.1'], capture_output=True, text=True)
        self.assertEqual(passed.returncode, 0)

    def test_query_threshold_catches_hidden_regression(self):
        example = Path(__file__).with_name('example.json')
        script = Path(__file__).with_name('retrieval_compare.py')
        result = subprocess.run([sys.executable, str(script), str(example), '--k', '2', '--max-drop', '0.1', '--max-query-drop', '0.2'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('"query": "timeout"', result.stdout)

    def test_threshold_boundary_and_invalid_cli_inputs(self):
        example = Path(__file__).with_name('example.json')
        script = Path(__file__).with_name('retrieval_compare.py')
        def run(*args):
            return subprocess.run([sys.executable, str(script), str(example), '--k', '2', *args], capture_output=True, text=True)
        self.assertEqual(run('--max-query-drop', '0.5').returncode, 0)
        self.assertEqual(run('--max-query-drop', '0.499').returncode, 1)
        self.assertEqual(run('--max-drop', 'nan').returncode, 2)
        self.assertEqual(run('--max-query-drop', '-1').returncode, 2)
        self.assertEqual(run('--k', '0').returncode, 2)

    def test_empty_trec_run_and_duplicate_judgments(self):
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p/'qrels').write_text('q 0 a 1\n', encoding='utf-8')
            (p/'run').write_text('', encoding='utf-8')
            parsed = load_trec(p/'qrels', (p/'run', p/'run'))
            self.assertEqual(evaluate(parsed['judgments'], parsed['baseline'], 1)['q']['recall'], 0)
            (p/'qrels').write_text('q 0 a 1\nq 0 a 1\n', encoding='utf-8')
            with self.assertRaises(ValueError):
                load_trec(p/'qrels', (p/'run', p/'run'))


if __name__ == '__main__':
    unittest.main()
