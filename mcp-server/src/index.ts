#!/usr/bin/env node
import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { z } from "zod";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { access, mkdir, mkdtemp, readFile } from "node:fs/promises";
import { constants as fsConstants } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const execFileAsync = promisify(execFile);
const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO_ROOT = path.resolve(HERE, "../..");
const DEFAULT_CLI = path.join(REPO_ROOT, "src", "cli.py");
const PYTHON =
  process.env.CMMS_AUDIT_PYTHON ??
  (process.platform === "win32" ? "python" : "python3");

const EVIDENCE_B6059 = {
  row: "B-6059 · HPT-03",
  raw: {
    off: "2025-03-10",
    on: "2025-03-25",
    tsn_off: 407.9,
    tsn_on: 498.4,
    row_level: "fail",
  },
  repaired: {
    off: "2025-03-25",
    on: "2025-03-10",
    tsn_off: 498.4,
    tsn_on: 407.9,
    row_level: "pass",
    days_on_wing: 15,
  },
  why_it_matters:
    "The raw row looks like a backwards interval; swapping both column pairs makes it a valid 15-day event. This proves the whole-column mapping fix on one row, while the audit still reports 29 remaining failures.",
  counter_example: {
    row: "B-6036 · HPT-05",
    after_swap: "fail",
    note: "Raw looks plausible, but after the global swap it becomes a remaining failure. A mapping fix is not a row-by-row success guarantee.",
  },
};

const MCP_SERVER = new McpServer(
  { name: "cmms-audit-mcp", version: "0.1.0" },
  {
    capabilities: { tools: {} },
    instructions:
      "Use audit_cmms_export to run a local CMMS / maintenance CSV or XLSX through the CMMS import audit. Read summary.trust_score and summary.usable before quoting any savings number. This is a sample, anonymized case, not a client case.",
  },
);

async function exists(filePath: string): Promise<boolean> {
  try {
    await access(filePath, fsConstants.F_OK);
    return true;
  } catch {
    return false;
  }
}

async function resolveInput(value: string, label: string): Promise<string> {
  const absolute = path.isAbsolute(value) ? value : path.resolve(REPO_ROOT, value);
  if (!(await exists(absolute))) {
    throw new Error(`${label} not found: ${absolute}`);
  }
  return absolute;
}

type AuditInput = {
  path: string;
  schema_path?: string;
  out_dir?: string;
  name?: string;
  lang?: "en" | "zh";
};

async function runAudit(input: AuditInput) {
  const file = await resolveInput(input.path, "CSV/XLSX");
  const outDir = input.out_dir
    ? path.resolve(REPO_ROOT, input.out_dir)
    : await mkdtemp(path.join(os.tmpdir(), "cmms-audit-"));

  await mkdir(outDir, { recursive: true });

  const name = input.name ?? path.basename(file, path.extname(file));
  const args: string[] = [];

  if (await exists(DEFAULT_CLI)) {
    args.push(DEFAULT_CLI);
  } else {
    args.push("-m", "cmms_audit.cli");
  }

  args.push(file, "--out", outDir, "--lang", input.lang ?? "en", "--name", name);

  if (input.schema_path) {
    args.push("--schema", await resolveInput(input.schema_path, "Schema JSON"));
  }

  const env = {
    ...process.env,
    PYTHONPATH: [path.join(REPO_ROOT, "src"), process.env.PYTHONPATH]
      .filter(Boolean)
      .join(path.delimiter),
  };

  try {
    await execFileAsync(PYTHON, args, {
      cwd: REPO_ROOT,
      env,
      timeout: 120_000,
      maxBuffer: 20 * 1024 * 1024,
    });
  } catch (error) {
    const detail =
      error && typeof error === "object" && "stderr" in error
        ? String((error as { stderr?: unknown }).stderr ?? "")
        : error instanceof Error
          ? error.message
          : String(error);
    throw new Error(`CMMS audit failed: ${detail.trim() || "unknown error"}`);
  }

  const summaryPath = path.join(outDir, "summary.json");
  const summary = JSON.parse(await readFile(summaryPath, "utf8"));

  return {
    ok: true,
    summary,
    artifacts: {
      summary: summaryPath,
      report_html: (await exists(path.join(outDir, "report.html")))
        ? path.join(outDir, "report.html")
        : null,
      issues: path.join(outDir, "issues.csv"),
      repaired_rows: path.join(outDir, "repaired_rows.csv"),
    },
  };
}

function explainSummary(summary: Record<string, unknown>) {
  const issueCounts = (summary.issue_counts ?? {}) as Record<string, number>;
  const topIssues = Object.entries(issueCounts)
    .sort((a, b) => Number(b[1]) - Number(a[1]))
    .slice(0, 4)
    .map(([type, count]) => ({ type, count }));

  const raw = (summary.raw_metrics ?? {}) as Record<string, number>;
  const repaired = (summary.repaired_metrics ?? {}) as Record<string, number>;

  return {
    verdict: summary.swap_detected
      ? "Global column-pair swap detected. Use repaired_rows.csv for interval math; keep issues.csv for row-level exceptions."
      : "No global column-pair swap detected. Treat the export as-is and review row-level failures.",
    headline: `${summary.rows} rows, trust ${summary.trust_score}/100, usable ${summary.usable}`,
    before_after: {
      raw: { trust: raw.trust, usable: raw.usable, fail: raw.fail },
      repaired: {
        trust: repaired.trust,
        usable: repaired.usable,
        fail: repaired.fail,
      },
    },
    top_issues: topIssues,
    next_actions: [
      "Quote usable rows and trust score, not raw row count.",
      "Do not delete duplicate or overlapping rows without an owner decision; export issues.csv for review.",
      "Re-run with a custom --schema if the source headers differ from the built-in aliases.",
      "Treat this as a sample audit, not a client-validated savings claim.",
    ],
  };
}

MCP_SERVER.registerTool(
  "audit_cmms_export",
  {
    title: "Audit a CMMS / maintenance export",
    description:
      "Run the CMMS import audit on a local CSV or XLSX file. Detects whole-column date/TSN-CSN swaps, scores trust and usable rows, and writes summary.json, report.html, issues.csv, and repaired_rows.csv.",
    inputSchema: {
      path: z
        .string()
        .describe("Absolute path, or path relative to the repository root, to a CSV/XLSX export."),
      schema_path: z
        .string()
        .optional()
        .describe("Optional JSON schema mapping canonical fields to source headers."),
      out_dir: z
        .string()
        .optional()
        .describe("Optional output directory. Defaults to a new temp directory."),
      name: z.string().optional().describe("Optional report name. Defaults to the file stem."),
      lang: z
        .enum(["en", "zh"])
        .default("en")
        .describe("Report language. Defaults to en."),
    },
    annotations: {
      readOnlyHint: false,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  async (args) => {
    try {
      const result = await runAudit(args);
      return {
        content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: error instanceof Error ? error.message : String(error),
          },
        ],
        isError: true,
      };
    }
  },
);

MCP_SERVER.registerTool(
  "explain_audit_summary",
  {
    title: "Explain a CMMS audit summary",
    description:
      "Read a summary.json from audit_cmms_export and return a compact verdict, before/after metrics, top issues, and safe next actions.",
    inputSchema: {
      summary_path: z
        .string()
        .describe("Absolute path, or path relative to the repository root, to summary.json."),
    },
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  async (args) => {
    try {
      const summaryPath = await resolveInput(args.summary_path, "summary.json");
      const summary = JSON.parse(await readFile(summaryPath, "utf8"));
      return {
        content: [
          {
            type: "text",
            text: JSON.stringify(explainSummary(summary), null, 2),
          },
        ],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: error instanceof Error ? error.message : String(error),
          },
        ],
        isError: true,
      };
    }
  },
);

MCP_SERVER.registerTool(
  "explain_b6059",
  {
    title: "Explain the B-6059 evidence row",
    description:
      "Return the exact raw and repaired values for the one-row proof in the CMMS case study, plus the B-6036 counter-example.",
    annotations: {
      readOnlyHint: true,
      destructiveHint: false,
      idempotentHint: true,
      openWorldHint: false,
    },
  },
  async () => ({
    content: [
      {
        type: "text",
        text: JSON.stringify(EVIDENCE_B6059, null, 2),
      },
    ],
  }),
);

async function main() {
  const transport = new StdioServerTransport();
  await MCP_SERVER.connect(transport);
  console.error("cmms-audit-mcp running on stdio");
}

main().catch((error) => {
  console.error("cmms-audit-mcp failed:", error);
  process.exit(1);
});
