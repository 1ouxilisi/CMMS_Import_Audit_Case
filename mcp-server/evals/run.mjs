import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");
const CASES = JSON.parse(await readFile(path.join(HERE, "cases.json"), "utf8"));

const transport = new StdioClientTransport({
  command: process.execPath,
  args: [path.join(HERE, "../dist/index.js")],
  cwd: ROOT,
  env: {
    ...process.env,
    CMMS_AUDIT_PYTHON: process.env.CMMS_AUDIT_PYTHON ?? "python3",
  },
  stderr: "pipe",
});

const client = new Client(
  { name: "cmms-audit-mcp-eval", version: "0.1.0" },
  { capabilities: {} },
);

await client.connect(transport);

function textOf(result) {
  if (result.isError) {
    const message = result.content?.find((part) => part.type === "text")?.text;
    throw new Error(message || "MCP tool returned an error");
  }
  const text = result.content?.find((part) => part.type === "text")?.text;
  if (!text) throw new Error("MCP tool returned no text content");
  return text;
}

const started = performance.now();

const audit = await client.callTool({
  name: "audit_cmms_export",
  arguments: {
    path: "data/sample_cmms_export.csv",
    name: "eval",
  },
});
const auditPayload = JSON.parse(textOf(audit));
const summary = auditPayload.summary;

const explanation = JSON.parse(
  textOf(
    await client.callTool({
      name: "explain_audit_summary",
      arguments: { summary_path: auditPayload.artifacts.summary },
    }),
  ),
);

const evidence = JSON.parse(
  textOf(
    await client.callTool({
      name: "explain_b6059",
      arguments: {},
    }),
  ),
);

const toolLatencyMs = performance.now() - started;

const topIssue = Object.entries(summary.issue_counts ?? {}).sort(
  (a, b) => Number(b[1]) - Number(a[1]),
)[0];

const answers = {
  summary: {
    rows: summary.rows,
    unique_events: summary.unique_events,
    raw_usable: summary.raw_metrics?.usable,
    repaired_usable: summary.repaired_metrics?.usable,
    raw_trust: summary.raw_metrics?.trust,
    repaired_trust: summary.repaired_metrics?.trust,
    swap_detected: summary.swap_detected,
    top_issue: topIssue ? { type: topIssue[0], count: topIssue[1] } : null,
  },
  evidence: {
    raw_off: evidence.raw?.off,
    repaired_days: evidence.repaired?.days_on_wing,
    repaired_level: evidence.repaired?.row_level,
    b6036_after_swap: evidence.counter_example?.after_swap,
  },
  artifact_for_intervals: "repaired_rows.csv",
  disclaimer: "SAMPLE / anonymized / not a client case",
};

function getByPath(value, dottedPath) {
  return dottedPath.split(".").reduce((current, key) => {
    if (current === null || current === undefined) return undefined;
    return current[key];
  }, value);
}

function same(a, b) {
  return JSON.stringify(a) === JSON.stringify(b);
}

const toolResults = CASES.map((testCase) => {
  const actual = getByPath(answers, testCase.answer_path);
  return {
    id: testCase.id,
    question: testCase.question,
    expected: testCase.expected,
    actual,
    pass: same(actual, testCase.expected),
  };
});

// Zero-information control: no tools, no data. It exists to prove the harness
// fails when the tool surface is absent; it is not an LLM baseline.
const controlResults = CASES.map((testCase) => ({
  id: testCase.id,
  expected: testCase.expected,
  actual: null,
  pass: false,
}));

const toolPassed = toolResults.filter((result) => result.pass).length;
const controlPassed = controlResults.filter((result) => result.pass).length;
const toolAccuracy = toolPassed / CASES.length;
const controlAccuracy = controlPassed / CASES.length;

const report = {
  generated_at: new Date().toISOString(),
  sample: "data/sample_cmms_export.csv",
  note: "Deterministic tool-contract eval. No model is called. The no-tool arm is a zero-information control, not an LLM baseline.",
  metrics: {
    cases: CASES.length,
    tool_calls: 3,
    tool_passed: toolPassed,
    tool_accuracy: Number(toolAccuracy.toFixed(4)),
    tool_latency_ms: Math.round(toolLatencyMs),
    control_passed: controlPassed,
    control_accuracy: Number(controlAccuracy.toFixed(4)),
    explanation_verdict: explanation.verdict,
  },
  cases: toolResults,
};

await writeFile(
  path.join(HERE, "results.json"),
  `${JSON.stringify(report, null, 2)}\n`,
  "utf8",
);

const label = (result) => (result.pass ? "PASS" : "FAIL");
console.log("case".padEnd(24), "tool", "control");
for (let index = 0; index < CASES.length; index += 1) {
  console.log(
    CASES[index].id.padEnd(24),
    label(toolResults[index]).padEnd(4),
    label(controlResults[index]),
  );
}
console.log("");
console.log(
  `tool: ${toolPassed}/${CASES.length} (${(toolAccuracy * 100).toFixed(1)}%) | 3 tool calls | ${Math.round(toolLatencyMs)} ms`,
);
console.log(
  `no-tool control: ${controlPassed}/${CASES.length} (${(controlAccuracy * 100).toFixed(1)}%)`,
);

await client.close();

if (toolPassed !== CASES.length || controlPassed !== 0) {
  process.exitCode = 1;
}
