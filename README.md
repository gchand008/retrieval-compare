# Retrieval Compare

### Inspect changes in retrieved relevant documents

Run `retrieval-compare examples/relevant-document-swap.json --k 1 --relevant-changes` (or use `python -m retrieval_compare`). The example loses one judged relevant document and gains another while all metric deltas stay at zero.

The diagnostic counts lost, gained and retained documents per query. Totals sum query-document pairs, so a document can contribute to more than one query. It uses the existing top-k ranking and positive relevance grades. A missing query in one run contributes an empty set for that run. Enable it through the API with `compare(data, k, relevant_changes=True)`.

Add `--include-document-ids` together with `--relevant-changes` to return sorted document IDs per query. The API equivalent is `include_document_ids=True` with `relevant_changes=True`. The default diagnostic omits document IDs, but JSON still contains query IDs. Keep sensitive IDs out of shared logs and CI artifacts. The diagnostic leaves metrics and CI exit decisions unchanged. A changed document may still provide equivalent evidence.

Thanks to [danielfullsite for the public example and suggestion](https://github.com/gchand008/retrieval-compare/issues/1#issuecomment-7796939433).

Compare two ranked retrieval runs against the same relevance judgments. It reports recall@k, reciprocal rank@k and linear-gain nDCG@k per query and macro-averaged deltas. The tool runs offline with Python 3.10+ and the standard library.

Install from a local checkout with `python -m pip install .`. Then run `retrieval-compare example.json --k 2`, or invoke the installed module with `python -m retrieval_compare example.json --k 2` using the same Python interpreter. Installation uses setuptools. The installed tool has no runtime dependencies. To run without installation, use the commands below.

```sh
python retrieval_compare.py example.json --k 2
python -m unittest -v
```

The JSON file contains `judgments`, `baseline`, and `candidate` objects keyed by query ID. Judgments are lists of relevant IDs or objects mapping IDs to nonnegative integer grades. Run lists are ranked highest first. Missing query IDs in a run score zero. A query with no judgment records, duplicate IDs, extra run queries and malformed input are rejected. Queries with only zero grades score zero. The output includes per-query metric deltas so a mean does not hide regressions.

TREC qrels and run files can be compared directly:

```sh
python retrieval_compare.py --qrels qrels.txt --baseline baseline.run --candidate candidate.run --k 10 --max-drop 0.05
```

Qrels use `query 0 document relevance`; runs use `query Q0 document rank score tag`. Ranking uses descending scores with ascending document ID as a deterministic tie-break; the supplied rank is checked but does not override score. Other evaluation providers can break score ties differently. Use unique scores encoding the intended ranking for cross-tool comparisons. The command emits JSON and exits 1 if an aggregate metric drops by more than the specified absolute threshold, 2 for invalid input, and 0 otherwise. The threshold is a CI rule, not a statistical significance test.

Use `--max-query-drop 0.2` to fail if any individual query's metric falls by more than 0.2, even when average scores remain stable. You can set both thresholds together. The JSON `query_regressions` entries identify the query, metric, and delta.

In `example.json`, mean reciprocal rank stays at 0.75, while one query falls from 1.0 to 0.5 and another improves. An aggregate gate alone can miss this individual regression. A drop exactly equal to a threshold passes; only a strictly larger drop fails. Values use floating-point arithmetic.

For a CI job, check out the repository, set up Python 3.10 or newer and run:

```sh
python retrieval_compare.py --qrels qrels.txt --baseline baseline.run --candidate candidate.run --k 10 --max-drop 0.05 --max-query-drop 0.2 > comparison.json
```

Store judgment and run files in the CI workspace. A passing comparison exits 0, a threshold failure exits 1, and invalid input exits 2. Output contains query identifiers, which can be sensitive. Review reports before uploading CI artifacts. Evaluation runs locally and opens no network connections. The included workflow checks the installed wheel on Linux and Windows.

Scores describe only the supplied judgments and run rankings. Unjudged items count as nonrelevant. Recall counts grades above zero, reciprocal rank is the reciprocal of the first positive result's rank, and nDCG uses the given grade as linear gain with log-base-2 discount and an ideal ranked list. Grades from zero to 30 are supported. The tool does not retrieve documents, generate embeddings, assess answer quality, or establish statistical significance. Identifiers may still be sensitive. Keep input and output local as appropriate.

For an optional independent-library check, install `ir-measures==0.4.3` in a separate virtual environment and run `python verify_ir_measures.py`. The bundled example matched the library for all three aggregate metrics on Python 3.13. The example has only two synthetic queries and is not a benchmark or evidence of broader accuracy.

For a larger reproducible local example, obtain Stanford's [SQuAD v1.1 development set](https://rajpurkar.github.io/SQuAD-explorer/), distributed under CC BY-SA 4.0. Run `python make_squad_example.py /path/to/dev-v1.1.json`, then compare the three files in `local-squad/` using the TREC command above. The script checks the dataset SHA-256, selects the first 100 questions from the first 20 articles and compares term overlap with BM25 across 888 paragraphs. The originating paragraph is a proxy relevance label and other paragraphs may also contain the answer. This convenience subset is not representative and uses no LLM. On this run, overlap and BM25 recall@10 were 0.89 and 0.93, while nDCG@10 was 0.7199 and 0.7015. All three aggregate metrics for both runs matched `ir-measures==0.4.3` after encoding tie-broken rankings with unique scores. Dataset text is kept local and is not bundled with the application.

The tool addresses comparison of retrieval runs before examining generation. Existing frameworks include [ir-measures](https://ir-measur.es/en/latest/) and [ranx](https://github.com/AmenRa/ranx). This small CLI is an offline, dependency-free option with a deliberately narrow input format. Free distribution is possible via a public repository after release review and approval.

Application code and the synthetic example use the MIT license. The dataset generator uses [SQuAD v1.1](https://rajpurkar.github.io/SQuAD-explorer/), introduced by Pranav Rajpurkar, Jian Zhang, Konstantin Lopyrev, and Percy Liang ([paper](https://aclanthology.org/D16-1264/)). The dataset is licensed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). This repository distributes only the generator. The optional reference checker uses [ir-measures 0.4.3](https://pypi.org/project/ir-measures/0.4.3/) (Apache-2.0). See MacAvaney, Macdonald, and Ounis, [Streamlining Evaluation with ir-measures](https://doi.org/10.1007/978-3-030-99739-7_38).

A static browser interface could help users inspect per-query regressions without installing Python. The current CLI is useful in CI and already emits per-query JSON. A browser interface would need careful local file handling and accessible reporting; its additional usefulness has not yet been assessed with users.

## Reproduce CI exit codes

Run `python examples/ci-example.py`. The bundled fixture demonstrates exit 0 for a passing aggregate threshold, 1 for a per-query regression, and 2 for an invalid threshold. The thresholds check recall, reciprocal rank and nDCG.

[Run a paired TREC regression gate in CI](examples/ci/README.md) and inspect document swaps that leave scores unchanged.
