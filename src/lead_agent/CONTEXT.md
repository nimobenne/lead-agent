# Research run

Reads the policy, company index, allowed fixture pages and past-contact records.
The model chooses tools. Code checks quote provenance and contact exclusions.
Gold labels are outside the tools' allowed sources. Website text stays inside
untrusted JSON data in tool results.

Each request checks the step, time and dollar limits. Before generation, the
trace stores a worst-case reservation. An uncertain response is not retried.
The run writes its decision, trace and a pending draft for fits only. It never
sends messages. Interactive review is the only approval entry point.

Check: `uv run python -m lead_agent.check`. A failed check stops the build.
