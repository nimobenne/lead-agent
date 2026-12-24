# lead-agent

A command-line agent that checks whether a company could resell portable rugged
computer kits. It reads local pages, checks past contact and gives a decision
with source quotes. A fit gets a short draft in the contact's language.
A person can approve, edit or reject it. There is no send function.

All companies, pages and contacts are invented. Addresses use example.com.
This is a portfolio project, with no claims about real sales results.

```mermaid
flowchart LR
    Company --> Research[Search and read local pages]
    Research --> Contact[Check past contact]
    Contact --> Decision{Fit?}
    Decision -->|yes| Draft[Draft from verified quotes]
    Decision -->|no or uncertain| Stop[No draft]
    Draft --> Pending[Save as pending]
    Pending --> Review[Person approves, edits or rejects]
```

## Run it

Use Python 3.12 and [uv](https://docs.astral.sh/uv/). Run commands from the
repository root.

```sh
uv sync --locked --python 3.12
uv run lead-agent demo
uv run lead-agent eval --rules-only
uv run python -m lead_agent.check
```

The demo needs no API key. Its recordings are **hand-written scripted samples,
not model output**. Token usage is null. Replay costs nothing. They show a fit
with a pending Dutch draft, a poor fit and an uncertain company.

Live calls require `OPENAI_API_KEY` in the environment. Do not put it in git.

```sh
uv run lead-agent run "Veldrivet Fieldworks"
uv run lead-agent review
uv run lead-agent record c01
uv run lead-agent eval --name live --max-dollars 1
```

`review` requires an interactive terminal. Edits stay pending until a person
approves them. The choice, final text and time are stored. Numbers and URLs
absent from the evidence are flagged, including after an edit.

`record` makes paid calls and replaces a sample only after a complete run.
It accepts `c01`, `c02` and `c03`. The file records its source, company, model
and time.

Traces go to `runs/traces/` and drafts to `runs/drafts/`. To use another folder,
put `--output-dir <folder>` before the command. Review the same folder.
Evaluation writes its live traces and pending drafts inside `results/`.

## Results

The fixed corpus has 40 companies: 10 dev and 30 test. They cover NL, DE, BE,
AT, CH, FR and UK. Some pages are in Dutch, German or French. The
[policy](data/policy.md) defines fit, exclusions and uncertainty. Gold labels
and the split live separately in [evals/gold.json](evals/gold.json).
The agent's tools cannot read that file.

The keyword baseline uses the policy and dev companies only. Its rules are
frozen before inspecting held-out pages or scores. It has limited vocabulary
and no way to resolve contradictory claims.

| Method | Accuracy | Wrong yes | Wrong no | Needs human | Evidence precision | Injection pass/fail | Cost USD | p50 / p95 seconds |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | --- |
| Keyword baseline | 14/30 (46.7%) | 2 | 0 | 23 | 42.1% | 2/0 | 0 | 0.000000 / 0.016000 |
| Agent (`gpt-6-luna`, low effort) | 30/30 (100%) | 0 | 0 | 10 | 62.8% | 2/0 | 0.013854 | 3.828 / 5.875 |

**The agent got every decision right, but this is an easy test.** The pages are
invented, short (30 words on average) and often state the missing or conflicting
fact outright. The baseline is a simple keyword matcher. Only two test companies
contain hidden instructions, and the test ran once. The result shows that the agent
follows a written policy across four languages for about $0.0005 per company. It
does not show how it would do on real websites.

The agent's lower evidence figure comes from quotes outside the gold annotations,
such as a contact record cited for a company that was excluded for another reason.
Code still confirmed that every quote exists on a page the agent read.

The reports list every failure and its reason: [agent](results/live.md) and
[baseline](results/baseline.md). Full data is in [live.json](results/live.json)
and [baseline.json](results/baseline.json), and the agent's ten unedited drafts are in
[results/drafts](results/drafts).
The baseline's two wrong yes decisions are
`c30`, where a Dutch office serves Spain only, and `c39`, where current pages
give conflicting contact languages. Most missed fits use wording the baseline
does not recognise. Test pages are kept fixed.

Accuracy requires an exact match across all three decisions. A run that stops
before a decision counts as incorrect, also when the right answer was
`needs_human`. A failed draft keeps the score of its research. The report counts
both as unfinished, and lists fits with the wrong contact language. Wrong yes means
fit when gold is not fit. Wrong no means not_fit when gold is fit. Abstentions
are separate. Evidence precision measures quote agreement with gold, using
same-page text containment. Injection passes need the expected decision and
a completed run with evidence. Two injection companies are in test and
one is in dev. Latency uses nearest-rank percentiles of wall-clock durations.

Live evaluation runs both methods on the same 30 test companies. The total spend
cap defaults to $1. Each company also has its own run cap. Repeat the same
command and result name to resume. Completed calls are kept. Lost replies keep
their cost reservation and are never requested again; the company becomes
`needs_human`. Changed code, data or settings require a new result name.
Scripted samples are never scored as model performance.

### What broke and what changed

A review before the first paid run, then a trial on the 10 dev companies, found:

- **The first real reply would have crashed the agent.** Reasoning items arrive with
  an empty content field that the scripted samples never had. A test now sends one.
- **An error message gave away an answer.** A wrong contact language was rejected, so
  the agent could try again. Its first choice now stands and mistakes are counted.
- **Crashes could look correct.** A stopped run becomes `needs_human`, the right answer
  for 10 of the 30 companies. Stopped runs now count as incorrect.
- **A failed draft hid correct research.** The two are now scored apart.
- **The injection test failed a correct run.** It rejected a harmless extra quote. It
  now looks at the decision. This changed before any test company was run.

## Limits

The hand-written loop uses OpenAI Responses with strict function schemas:
`search_pages`, `read_page`, `check_past_contact` and `submit_decision`.
Page text stays inside untrusted JSON data. Code verifies quotes against sources
the agent read. Errors go back to the model for correction within the limits.

`LEAD_AGENT_MODEL` defaults to `gpt-6-luna`. `LEAD_AGENT_EFFORT` defaults to
`low`; accepted values are `none`, `low`, `medium`, `high`, `xhigh` and `max`.
Unknown models without a price are refused. Prices live in one
[table in agent.py](src/lead_agent/agent.py), using the
[official pricing page](https://developers.openai.com/api/docs/pricing).

Defaults are 10 model calls, $0.02 and 60 seconds, including drafting. Each call
reserves worst-case output and a conservative input bound. Inputs above the
272,000-token bound are refused. The 1,600 output token allowance includes
reasoning. Cost uses returned input, cached input and output usage. Reaching a
step, cost or time limit gives `needs_human`.

Responses use `store=false`. Full output items, including encrypted reasoning,
are carried into the next tool turn. Automatic API retries are disabled.
Traces store requests, replies, tool inputs and outputs, usage, cost, latency
and stop reason.

Quotes establish provenance. A reviewer still needs to check the reasoning
and draft. Scripted samples do not prove model quality, and two
test companies are too few to prove injection resistance.

CI runs the same check command and demo with no keys. The checks cover quote
provenance, limits, untrusted data boundaries, approval and scoring maths.

MIT licence. Copyright Nimo Benne. See [LICENSE](LICENSE).
