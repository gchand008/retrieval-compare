"""Create an offline retrieval comparison from a locally downloaded SQuAD dev file."""
import hashlib
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

EXPECTED = '95aa6a52d5d6a735563366753ca50492a658031da74f301ac5238b03966972c9'
OUT = Path(__file__).resolve().parent / 'local-squad'


def tokens(text):
    return re.findall(r'[a-z0-9]+', text.lower())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dataset', type=Path, help='Path to SQuAD v1.1 dev JSON')
    args = parser.parse_args()
    raw = args.dataset.read_bytes()
    if hashlib.sha256(raw).hexdigest() != EXPECTED:
        raise ValueError('SQuAD checksum mismatch')
    articles = json.loads(raw)['data'][:20]
    paragraphs = [p for article in articles for p in article['paragraphs']]
    docs = [Counter(tokens(p['context'])) for p in paragraphs]
    df = Counter(t for doc in docs for t in doc)
    lengths = [sum(doc.values()) for doc in docs]
    avg = sum(lengths) / len(docs)
    queries = [(q['id'], q['question'], i) for i, p in enumerate(paragraphs) for q in p['qas']][:100]
    OUT.mkdir(exist_ok=True)
    with (OUT/'qrels.txt').open('w', encoding='utf-8', newline='\n') as qrels, \
         (OUT/'overlap.run').open('w', encoding='utf-8', newline='\n') as overlap, \
         (OUT/'bm25.run').open('w', encoding='utf-8', newline='\n') as bm25:
        for qid, question, target in queries:
            qrels.write(f'{qid} 0 d{target:05} 1\n')
            terms = set(tokens(question))
            scores = []
            for i, doc in enumerate(docs):
                simple = sum(t in doc for t in terms)
                weighted = sum(math.log(1 + (len(docs) - df[t] + .5) / (df[t] + .5)) *
                               doc[t] * 2.2 / (doc[t] + 1.2 * (.25 + .75 * lengths[i] / avg))
                               for t in terms if doc[t])
                scores.append((i, simple, weighted))
            for stream, name, index in ((overlap, 'overlap', 1), (bm25, 'bm25', 2)):
                ranked = sorted(scores, key=lambda row: (-row[index], row[0]))[:10]
                for rank, row in enumerate(ranked, 1):
                    # Encode the selected order with unique scores so evaluation
                    # libraries cannot apply different tie-breaking conventions.
                    stream.write(f'{qid} Q0 d{row[0]:05} {rank} {-rank} {name}\n')
    print(f'Created 100 query judgments and two top-10 runs across {len(docs)} paragraphs in {OUT}')


if __name__ == '__main__':
    main()
