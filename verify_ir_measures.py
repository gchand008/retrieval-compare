"""Cross-check the bundled example against ir-measures."""
import json
import math
from pathlib import Path

import ir_measures
from ir_measures import RR, R, nDCG

from retrieval_compare import compare

data = json.loads(Path(__file__).with_name('example.json').read_text(encoding='utf-8'))
result = compare(data, 2)
qrels = [ir_measures.Qrel(query, doc, 1) for query, docs in data['judgments'].items() for doc in docs]
for run_name in ('baseline', 'candidate'):
    run = [ir_measures.ScoredDoc(query, doc, float(-rank))
           for query, docs in data[run_name].items() for rank, doc in enumerate(docs)]
    measured = ir_measures.calc_aggregate([R@2, RR@2, nDCG@2], qrels, run)
    for metric, name in ((R@2, 'recall'), (RR@2, 'reciprocal_rank'), (nDCG@2, 'ndcg')):
        assert math.isclose(measured[metric], result['summary'][name][run_name], abs_tol=1e-12)
    print(run_name, {str(k): v for k, v in measured.items()})

graded = {'q': {'a': 3, 'b': 1, 'c': 0}}
ranked = {'q': ['b', 'a', 'c']}
qrels = [ir_measures.Qrel(q, doc, grade) for q, docs in graded.items() for doc, grade in docs.items()]
run = [ir_measures.ScoredDoc(q, doc, -float(rank))
       for q, docs in ranked.items() for rank, doc in enumerate(docs)]
reference = ir_measures.calc_aggregate([R@2, RR@2, nDCG@2], qrels, run)
from retrieval_compare import evaluate
actual = evaluate(graded, ranked, 2)['q']
for metric, name in ((R@2, 'recall'), (RR@2, 'reciprocal_rank'), (nDCG@2, 'ndcg')):
    assert math.isclose(reference[metric], actual[name], abs_tol=1e-12)
print('graded', {str(k): v for k, v in reference.items()})
