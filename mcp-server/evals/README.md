# MCP tool-contract eval

A small, deterministic eval harness for the three MCP tools. It is **not** a model-quality benchmark: no LLM is called. It checks that the tool surface returns the facts an agent needs, and that the harness fails when the tools are absent.

## What it runs

- 14 cases in `cases.json`: row counts, trust scores, usable rows, swap detection, top issue, `B-6059`, `B-6036`, output artifact, and the sample disclaimer.
- One `tool` arm: starts the MCP server over stdio, calls `audit_cmms_export` once, `explain_audit_summary` once, and `explain_b6059` once.
- One `control` arm: zero-information baseline. It returns `null` for every case, so it must score 0/14. This proves the harness detects a missing or broken tool surface.

## Current result

```text
tool: 14/14 (100.0%) | 3 tool calls | ~1.4–2.1 s
no-tool control: 0/14 (0.0%)
```

Latency includes Python startup and one full audit of the 141-row sample. It is not a production SLA.

## Run

```bash
cd mcp-server
npm run build
npm run eval
```

The runner writes `evals/results.json` and exits non-zero unless the tool arm is 14/14 and the control arm is 0/14.

## What this does and does not prove

- **Does:** the tools expose the exact facts needed for these tasks; the schemas accept the inputs; the subprocess bridge works; the harness catches a missing tool surface.
- **Does not:** measure an LLM's reasoning, tool-selection policy, cost, or variance. A model can still choose the wrong tool or misread a correct result.

For a model-level eval, keep `cases.json` and replace the deterministic `tool` arm with a model adapter that must call the same tools. Track task success, tool-call count, latency, and cost against a no-tool baseline. The current control arm is only a harness sanity check, not that baseline.
