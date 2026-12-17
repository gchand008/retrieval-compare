# Retrieval Compare v0.2.0

Opt in to `--relevant-changes` to count judged relevant documents lost, gained, or retained within the cutoff. The diagnostic can reveal substitutions that leave recall, reciprocal rank, and nDCG unchanged. Aggregate counts sum query-document pairs.

Use `--include-document-ids` with the diagnostic to include sorted IDs. Counts-only output still contains query IDs in the existing JSON report. Default output, metric calculations, and CI exit decisions are unchanged.

[Public example and suggestion from danielfullsite](https://github.com/gchand008/retrieval-compare/issues/1#issuecomment-7796939433)
