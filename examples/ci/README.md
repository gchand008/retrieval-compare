# Catch a retrieval regression hidden by a better average

From the v0.2.0 source checkout with this example added, run the following with Python 3.10+.

```sh
python examples/ci/verify.py
```

The script checks six CLI invocations against synthetic data and exits 0 if the outcomes match. No network or third-party packages are needed. Each line below reports the child command's status.

| Case | Exit | What to check |
| --- | ---: | --- |
| aggregate only | 0 | All three means rise at k=2. |
| query gate | 1 | The returns query loses 1.0 on every metric. |
| aggregate breach | 1 | Reversing the runs drops all means by more than 0.05. |
| unchanged control | 0 | Comparing the baseline with itself passes both limits. |
| counts only | 0 | One relevant document leaves and another enters at k=1. |
| explicit IDs | 0 | The same swap loses a and gains b. |

## Inspect the failure

```sh
python -m retrieval_compare --qrels examples/ci/qrels.txt --baseline examples/ci/baseline.run --candidate examples/ci/candidate.run --k 2 --max-drop 0.05 --max-query-drop 0.20 --relevant-changes
```

Expect JSON and exit 1. Each query has one positive judgment. The baseline answers returns at rank 1. The candidate misses it but finds shipping at rank 1 and billing at rank 2. In summary, mean recall rises from 0.3333 to 0.6667, mean reciprocal rank from 0.3333 to 0.5000 and mean linear-gain nDCG from 0.3333 to 0.5436. The second-place hit earns full recall, half reciprocal rank and about 0.631 nDCG. Inspect query_regressions for the three drops. The limits apply to absolute score decreases across any metric. Equality passes.

## Inspect evidence turnover

```sh
python -m retrieval_compare examples/relevant-document-swap.json --k 1 --relevant-changes
python -m retrieval_compare examples/relevant-document-swap.json --k 1 --relevant-changes --include-document-ids
```

Both exit 0 with unchanged scores. Inspect per_query.q.relevant_document_changes. The first report contains counts and the second adds document_ids. The swap alone cannot tell you whether the replacement answers the same question. Diagnostics do not affect the gate.

## Use the gate

[gate.yml](gate.yml) is an inactive template for this checkout. Copy it into .github/workflows only after replacing the demonstration inputs with your own. The shipped candidate deliberately fails. Keep judgments and the reference run fixed, generate the candidate before comparison and use consistent opaque IDs across all three files. Use four columns for judgments (query, iteration, document, grade) and six for runs (query, Q0, document, rank, score, tag). Use unique scores in descending preference order.

The shell sends JSON to runner temporary storage and propagates the CLI exit status. Exit 2 means an input or argument problem. Keep sensitive data out of source control and untrusted pull requests. Even counts-only reports expose query IDs. Keep document IDs disabled in CI, avoid logging raw reports and review any artifact before sharing it. This example demonstrates integration locally and makes no claim about external use.
