# Evaluation

Reads `gold.json`, the fixed 30 test companies and both decision methods.
The CLI evaluator in `src/lead_agent/evaluation.py` is the only runtime reader
of gold. Research and drafting tools cannot open it.

The keyword baseline uses the policy and dev companies only. Its frozen SHA256
is `158a4d4c2dc21bb777f83196415148eabfa73ddde5fb4f18994d0bd50326938f`.
It has no company-specific rules and is not tuned on test scores.

Writes `results/<name>.json`, a markdown table and live per-company traces.
A checkpoint precedes every paid request. Resume keeps completed runs and treats
lost replies as uncertain, charges their reservations and never requests them again.
Changing settings, code or data requires a new result name. The total spend cap
is separate from each run's cap. Only one process can use a result name at a time.

Check: `uv run python -m lead_agent.check`. Bad gold quotes stop evaluation.
