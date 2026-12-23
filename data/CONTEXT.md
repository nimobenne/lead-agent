# Fixture data

Reads the reseller policy and invented business facts. Stores the company index,
one to four local pages per company, and separate past-contact records. The index
contains no labels. All names and contact details are fictional. Exact full-name
web searches are a quick collision check, not a trademark search.

The evaluator keeps labels and the fixed 10 dev / 30 test split in
`evals/gold.json`. Agent tools cannot open that file. Test pages and labels stay
fixed when the baseline or agent changes. Baseline development uses dev pages only.

Check: `uv run pytest tests/test_data.py`. Every gold quote must exist in its
source. A failed check stops evaluation.
