#!/usr/bin/env node
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, "../..");
const skillPath = path.join(root, "skills", "cmms-import-audit", "SKILL.md");
const serverPath = path.join(root, "mcp-server", "src", "index.ts");

const checks = [];
function check(name, fn) {
  try {
    const detail = fn();
    checks.push({ name, ok: true, detail: detail ?? "" });
  } catch (error) {
    checks.push({
      name,
      ok: false,
      detail: error instanceof Error ? error.message : String(error),
    });
  }
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

const text = readFileSync(skillPath, "utf8");
const server = readFileSync(serverPath, "utf8");

check("frontmatter delimiters", () => {
  assert(text.startsWith("---\n"), "SKILL.md must start with ---");
  const end = text.indexOf("\n---", 4);
  assert(end > 0, "frontmatter must close with ---");
  return `${end} bytes of frontmatter`;
});

check("skill name", () => {
  const match = text.match(/^name:\s*(.+)$/m);
  assert(match, "missing name field");
  assert(match[1].trim() === "cmms-import-audit", `unexpected name: ${match[1]}`);
  return match[1].trim();
});

check("description length", () => {
  const match = text.match(/^description:\s*(.+)$/m);
  assert(match, "missing description field");
  const description = match[1].trim();
  assert(description.length >= 40, "description is too short to route on");
  assert(description.length <= 1024, "description exceeds 1024 characters");
  return `${description.length} characters`;
});

check("MCP tool names", () => {
  for (const tool of ["audit_cmms_export", "explain_audit_summary", "explain_b6059"]) {
    assert(text.includes(tool), `skill does not mention ${tool}`);
    assert(server.includes(`"${tool}"`), `server does not register ${tool}`);
  }
  return "3 tools";
});

check("evidence pair", () => {
  for (const token of ["B-6059", "B-6036"]) {
    assert(text.includes(token), `skill does not mention ${token}`);
  }
  return "B-6059 + B-6036";
});

check("sample disclaimer", () => {
  assert(
    text.includes("SAMPLE / anonymized / not a client case"),
    "missing the sample disclaimer",
  );
  return "present";
});

check("metric consistency", () => {
  assert(text.includes("106"), "missing the 106 math-ready gate");
  assert(text.includes("24-test"), "missing the 24-test dbt layer");
  assert(text.includes("PASS=31"), "missing the dbt build composition");
  return "106 / 24-test / PASS=31";
});

check("line budget", () => {
  const lines = text.split("\n").length;
  assert(lines <= 200, `SKILL.md has ${lines} lines; limit is 200`);
  return `${lines} lines`;
});

let failed = 0;
for (const item of checks) {
  const status = item.ok ? "PASS" : "FAIL";
  if (!item.ok) failed += 1;
  console.log(`${status}  ${item.name}${item.detail ? ` — ${item.detail}` : ""}`);
}

console.log(`\nskill: ${checks.length - failed}/${checks.length} checks passed`);
if (failed > 0) process.exit(1);
