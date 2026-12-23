# Demo replies

Reads three dev companies through the normal tools. `c01.json`, `c02.json` and
`c03.json` contain hand-written scripted samples, not model output. Their token
usage is null and replay has zero API cost.

`uv run lead-agent record c01` makes a live run and replaces that sample only
after a complete decision and, for a fit, a draft. The recording stores source,
company ID, model, time and full Responses API output items. No gold labels are recorded.

Check: `uv run lead-agent demo`. A failed replay stops verification.
