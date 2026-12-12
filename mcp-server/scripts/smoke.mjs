import assert from "node:assert/strict";
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "../..");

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
  { name: "cmms-audit-mcp-smoke", version: "0.1.0" },
  { capabilities: {} },
);

await client.connect(transport);

const tools = await client.listTools();
const names = tools.tools.map((tool) => tool.name).sort();
assert.deepEqual(names, ["audit_cmms_export", "explain_audit_summary", "explain_b6059"]);

const audit = await client.callTool({
  name: "audit_cmms_export",
  arguments: {
    path: "data/sample_cmms_export.csv",
    name: "smoke",
  },
});

const auditText = audit.content?.[0]?.type === "text" ? audit.content[0].text : "";
const payload = JSON.parse(auditText);
assert.equal(payload.ok, true);
assert.equal(payload.summary.rows, 141);
assert.equal(payload.summary.usable, 106);
assert.equal(payload.summary.trust_score, 69.5);
assert.equal(payload.summary.swap_detected, true);
assert.ok(payload.artifacts.report_html);

const explained = await client.callTool({
  name: "explain_audit_summary",
  arguments: { summary_path: payload.artifacts.summary },
});
const explainedText =
  explained.content?.[0]?.type === "text" ? explained.content[0].text : "";
const explanation = JSON.parse(explainedText);
assert.match(explanation.verdict, /swap detected/i);
assert.equal(explanation.before_after.raw.usable, 5);
assert.equal(explanation.before_after.repaired.usable, 106);

const evidence = await client.callTool({
  name: "explain_b6059",
  arguments: {},
});
const evidenceText =
  evidence.content?.[0]?.type === "text" ? evidence.content[0].text : "";
const b6059 = JSON.parse(evidenceText);
assert.equal(b6059.row, "B-6059 · HPT-03");
assert.equal(b6059.repaired.days_on_wing, 15);
assert.equal(b6059.counter_example.after_swap, "fail");

const missing = await client.callTool({
  name: "audit_cmms_export",
  arguments: { path: "does-not-exist.csv" },
});
const missingText =
  missing.content?.[0]?.type === "text" ? missing.content[0].text : "";
assert.equal(missing.isError, true);
assert.match(missingText, /not found/i);

console.log(
  JSON.stringify(
    {
      ok: true,
      tools: names,
      rows: payload.summary.rows,
      usable: payload.summary.usable,
      trust: payload.summary.trust_score,
      b6059: b6059.repaired,
    },
    null,
    2,
  ),
);

await client.close();
