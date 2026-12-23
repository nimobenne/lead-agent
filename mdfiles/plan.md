# Plan: lead agent

Goal: a small agent whose decisions can be checked. It picks its own tools, shows its steps and is scored against known answers.

## How it works

Company name -> agent chooses tools (search, read page, check past contact) -> fit decision with evidence -> draft in the contact's language -> person approves, edits or rejects.

## Steps

Status lives in the GitHub issues. Do them in this order.

1. Test data: 40 invented companies with pages and correct answers.
2. Agent loop with tools, limits and a readable log of each run.
3. Approval step.
4. Score the agent against a simple rules-only version.
5. README, demo video and publish.

## Choices

- Python and the Claude API with tool use. Pick the model from current docs when building.
- A plain loop, no agent framework, so every step can be explained.
- Search and pages are local files, so results repeat and the demo is free to run.
- Command line only. No web app.

## Done

One command runs the demo, one command prints the scores, and the README shows both with failures included.
