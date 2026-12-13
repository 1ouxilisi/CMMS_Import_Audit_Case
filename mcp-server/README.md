# CMMS Audit MCP server

A small **TypeScript MCP server** that exposes the Python CMMS import audit to an AI agent over stdio. It is the agent-facing layer for the [CMMS import audit](../README.md) case study.

This is a **sample, anonymized** dataset. It is not a client case, and the server makes no savings claim.

## Why this exists

The underlying audit is deliberately deterministic Python. This server shows the other half of an agent product:

- TypeScript + `@modelcontextprotocol/sdk`
- explicit JSON schemas for each tool
- stdio transport and process lifecycle
- subprocess error handling and output validation
- a domain-specific explanation tool (`B-6059`) that keeps the agent from inventing evidence
- a deterministic 14-case eval harness with a zero-information control

It does **not** call an LLM. The model supplies the reasoning; the tools supply reproducible facts.

## Tools

| Tool | What it does | Side effects |
|---|---|---|
| `audit_cmms_export` | Runs the Python audit on a local CSV/XLSX; returns `summary.json` and artifact paths | writes a temp/report directory |
| `explain_audit_summary` | Reads a `summary.json`; returns verdict, before/after metrics, top issues, safe next actions | read-only |
| `explain_b6059` | Returns the exact raw/repaired `B-6059 · HPT-03` row and the `B-6036` counter-example | read-only |

`audit_cmms_export` input:

```json
{
  "path": "data/sample_cmms_export.csv",
  "schema_path": "schema.example.json",
  "out_dir": "out/mcp-smoke",
  "name": "sample",
  "lang": "en"
}
```

Only `path` is required. `out_dir` defaults to a fresh temp directory. `schema_path` is only needed for a non-standard export.

## Quick start

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[test]"
pytest -q

cd mcp-server
npm ci
npm run build
npm run smoke
npm run eval
```

`npm run smoke` starts the server over stdio, lists the three tools, audits the 141-row sample, checks `106` usable rows and trust `69.5`, and verifies the `B-6059` evidence row. It should print `"ok": true`.

`npm run eval` runs the 14-case tool-contract eval: `14/14` tool, `0/14` zero-information control, 3 tool calls. It is a contract eval, not a model-quality benchmark. See [`evals/README.md`](evals/README.md).

## Connect from an MCP client

Build first, then point the client at the compiled entry point. Use an absolute path.

```json
{
  "mcpServers": {
    "cmms-audit": {
      "command": "node",
      "args": [
        "/absolute/path/to/CMMS_Import_Audit_Case/mcp-server/dist/index.js"
      ],
      "env": {
        "CMMS_AUDIT_PYTHON": "python3"
      }
    }
  }
}
```

The server resolves the Python CLI at `../src/cli.py` relative to `dist/`, so it works from a checkout without installing the Python package. If you move `dist/` elsewhere, set `CMMS_AUDIT_CLI` to the absolute path of `src/cli.py`, or install the Python package and let the server fall back to `python3 -m cmms_audit.cli`.

Optional environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `CMMS_AUDIT_PYTHON` | `python3` (`python` on Windows) | Python executable |
| `CMMS_AUDIT_CLI` | `../src/cli.py` | Path to the Python CLI |

## Example result

```json
{
  "ok": true,
  "summary": {
    "rows": 141,
    "usable": 106,
    "trust_score": 69.5,
    "swap_detected": true,
    "raw_metrics": { "trust": 4.3, "usable": 5, "fail": 133 },
    "repaired_metrics": { "trust": 69.5, "usable": 106, "fail": 29 }
  },
  "artifacts": {
    "summary": "/tmp/cmms-audit-.../summary.json",
    "report_html": "/tmp/cmms-audit-.../report.html",
    "issues": "/tmp/cmms-audit-.../issues.csv",
    "repaired_rows": "/tmp/cmms-audit-.../repaired_rows.csv"
  }
}
```

## Eval harness

`evals/cases.json` defines 14 questions with expected answers. `evals/run.mjs` starts the server, calls the three tools, scores exact matches, and writes `evals/results.json`. The zero-information control returns `null` for every case, so a healthy run must be `14/14` tool and `0/14` control.

```text
tool: 14/14 (100.0%) | 3 tool calls | ~1.4–2.1 s
no-tool control: 0/14 (0.0%)
```

This is a deterministic tool-contract eval. It does not measure an LLM's reasoning, tool selection, variance, or cost. For a model-level eval, keep the cases and swap in a model adapter that must use the same tools; compare task success, tool-call count, latency, and cost against a no-tool baseline.

## Limits

- Local files only; no network calls.
- 120-second timeout per audit; 20 MB stdout/stderr buffer.
- The server does not delete or repair source rows. It writes new artifacts.
- `data/sample_cmms_export.csv` is synthetic/anonymized. Do not present it as a customer result.

## Files

```text
src/index.ts          # server, tools, subprocess bridge
scripts/smoke.mjs     # stdio end-to-end test
evals/cases.json      # 14 tool-contract cases
evals/run.mjs         # deterministic eval runner
evals/results.json    # latest eval report
package.json          # dependencies and scripts
tsconfig.json         # TypeScript build
```
