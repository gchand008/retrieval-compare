"""Compare two ranked retrieval runs against query relevance judgments."""
import argparse
import json
import math
from pathlib import Path


def load_trec(qrels_path, run_paths):
    judgments = {}
    for number, line in enumerate(qrels_path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        fields = line.split()
        if len(fields) != 4:
            raise ValueError(f"qrels line {number}: expected four columns")
        query, _, document, raw_grade = fields
        try:
            grade = int(raw_grade)
        except ValueError as exc:
            raise ValueError(f"qrels line {number}: grade must be an integer") from exc
        if grade < 0:
            raise ValueError(f"qrels line {number}: negative grades are unsupported")
        group = judgments.setdefault(query, {})
        if document in group:
            raise ValueError(f"qrels line {number}: duplicate judgment")
        group[document] = grade
    runs = []
    for path in run_paths:
        by_query = {}
        for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            fields = line.split()
            if len(fields) != 6:
                raise ValueError(f"run line {number}: expected six columns")
            query, _, document, raw_rank, raw_score, _ = fields
            try:
                rank, score = int(raw_rank), float(raw_score)
            except ValueError as exc:
                raise ValueError(f"run line {number}: invalid rank or score") from exc
            if rank < 1 or not math.isfinite(score):
                raise ValueError(f"run line {number}: rank and score must be finite and valid")
            group = by_query.setdefault(query, {})
            if document in group:
                raise ValueError(f"run line {number}: duplicate document")
            group[document] = score
        # TREC scores determine ranking; document ID breaks ties in ascending order.
        runs.append({q: [doc for doc, score in sorted(docs.items(), key=lambda item: (-item[1], item[0]))]
                     for q, docs in by_query.items()})
    return {'judgments': judgments, 'baseline': runs[0], 'candidate': runs[1]}


def evaluate(judgments, run, k):
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")
    if not isinstance(judgments, dict) or not judgments:
        raise ValueError("judgments must be a nonempty object")
    if not isinstance(run, dict):
        raise ValueError("run must be an object")
    unknown = set(run) - set(judgments)
    if unknown:
        raise ValueError("run includes query IDs without judgments")
    result = {}
    for query, relevant in judgments.items():
        if not isinstance(query, str) or not query:
            raise ValueError("query IDs must be nonempty strings")
        if isinstance(relevant, list):
            if not relevant or not all(isinstance(x, str) and x for x in relevant) or len(set(relevant)) != len(relevant):
                raise ValueError("each query needs a nonempty list of distinct relevant IDs")
            grades = {doc: 1 for doc in relevant}
        elif isinstance(relevant, dict) and relevant and all(isinstance(doc, str) and doc and type(grade) is int and 0 <= grade <= 30 for doc, grade in relevant.items()):
            grades = relevant
        else:
            raise ValueError("judgments must contain distinct IDs or integer grades between 0 and 30")
        retrieved = run.get(query, [])
        if not isinstance(retrieved, list) or not all(isinstance(x, str) and x for x in retrieved) or len(set(retrieved)) != len(retrieved):
            raise ValueError("ranked results must be lists of distinct nonempty IDs")
        relevant = {doc for doc, grade in grades.items() if grade > 0}
        hits = [doc in relevant for doc in retrieved[:k]]
        first = next((i for i, hit in enumerate(hits, 1) if hit), None)
        dcg = sum(grades.get(doc, 0) / math.log2(i + 1) for i, doc in enumerate(retrieved[:k], 1))
        ideal = sum(grade / math.log2(i + 1) for i, grade in enumerate(sorted(grades.values(), reverse=True)[:k], 1))
        result[query] = {'recall': sum(hits) / len(relevant) if relevant else 0.0, 'reciprocal_rank': 1 / first if first else 0.0, 'ndcg': dcg / ideal if ideal else 0.0}
    return result


def compare(data, k, *, relevant_changes=False, include_document_ids=False):
    if include_document_ids and not relevant_changes:
        raise ValueError("document IDs require the relevant-document diagnostic")
    if not isinstance(data, dict) or set(data) != {'judgments', 'baseline', 'candidate'}:
        raise ValueError("input needs judgments, baseline and candidate objects")
    a, b = evaluate(data['judgments'], data['baseline'], k), evaluate(data['judgments'], data['candidate'], k)
    metrics = ('recall', 'reciprocal_rank', 'ndcg')
    summary = {}
    for metric in metrics:
        base = sum(row[metric] for row in a.values()) / len(a)
        candidate = sum(row[metric] for row in b.values()) / len(b)
        summary[metric] = {'baseline': base, 'candidate': candidate, 'delta': candidate - base}
    changes = {metric: {
        'improved': [q for q in a if b[q][metric] > a[q][metric]],
        'regressed': [q for q in a if b[q][metric] < a[q][metric]],
    } for metric in metrics}
    result = {'k': k, 'queries': len(a), 'summary': summary, 'changes': changes,
              'per_query': {q: {'baseline': a[q], 'candidate': b[q],
                                'delta': {m: b[q][m] - a[q][m] for m in metrics}} for q in a}}
    if relevant_changes:
        totals = dict.fromkeys(('lost', 'gained', 'retained'), 0)
        for query, judgments in data['judgments'].items():
            relevant = ({doc for doc, grade in judgments.items() if grade > 0}
                        if isinstance(judgments, dict) else set(judgments))
            baseline = relevant.intersection(data['baseline'].get(query, [])[:k])
            candidate = relevant.intersection(data['candidate'].get(query, [])[:k])
            groups = {'lost': baseline - candidate, 'gained': candidate - baseline,
                      'retained': baseline & candidate}
            counts = {name: len(docs) for name, docs in groups.items()}
            diagnostic = {'counts': counts}
            if include_document_ids:
                diagnostic['document_ids'] = {name: sorted(docs) for name, docs in groups.items()}
            result['per_query'][query]['relevant_document_changes'] = diagnostic
            for name, count in counts.items():
                totals[name] += count
        result['relevant_document_changes'] = {'counts': totals}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file', type=Path, nargs='?')
    parser.add_argument('--qrels', type=Path)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--candidate', type=Path)
    parser.add_argument('--k', type=int, default=5)
    parser.add_argument('--max-drop', type=float, help='Fail CI if any aggregate metric drops by more than this amount')
    parser.add_argument('--max-query-drop', type=float, help='Fail CI if any per-query metric drops by more than this amount')
    parser.add_argument('--relevant-changes', action='store_true', help='Report counts of judged relevant documents lost, gained and retained within k')
    parser.add_argument('--include-document-ids', action='store_true', help='Include document IDs in the relevant-document diagnostic')
    args = parser.parse_args()
    try:
        if args.file and not any((args.qrels, args.baseline, args.candidate)):
            with args.file.open(encoding='utf-8-sig') as source:
                data = json.load(source)
        elif not args.file and all((args.qrels, args.baseline, args.candidate)):
            data = load_trec(args.qrels, (args.baseline, args.candidate))
        else:
            raise ValueError("supply a JSON file or all three TREC files")
        for name, threshold in (('max-drop', args.max_drop), ('max-query-drop', args.max_query_drop)):
            if threshold is not None and (not math.isfinite(threshold) or threshold < 0):
                raise ValueError(f"{name} must be a finite nonnegative number")
        result = compare(data, args.k, relevant_changes=args.relevant_changes,
                         include_document_ids=args.include_document_ids)
        if args.max_drop is not None:
            result['regressions'] = [name for name, scores in result['summary'].items() if scores['delta'] < -args.max_drop]
        if args.max_query_drop is not None:
            result['query_regressions'] = [
                {'query': query, 'metric': metric, 'delta': delta}
                for query, scores in result['per_query'].items()
                for metric, delta in scores['delta'].items()
                if delta < -args.max_query_drop
            ]
        print(json.dumps(result, indent=2))
        if result.get('regressions') or result.get('query_regressions'):
            return 1
    except (ValueError, OSError, RecursionError) as exc:
        parser.exit(2, f'Invalid input: {exc}\n')


if __name__ == '__main__':
    raise SystemExit(main())
