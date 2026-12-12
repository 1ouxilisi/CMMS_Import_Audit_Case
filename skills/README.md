# Agent skill

`cmms-import-audit/SKILL.md` packages the CMMS audit as a portable skill for MCP-capable agent clients. It defines when to use the audit, the order of tool calls, the evidence rules, and the output contract.

## Install

Copy the skill folder into the client's skills directory, then point the same client at the local MCP server.

```bash
mkdir -p ~/.claude/skills
cp -R skills/cmms-import-audit ~/.claude/skills/
```

Example MCP client entry:

```json
{
  "mcpServers": {
    "cmms-audit": {
      "command": "node",
      "args": ["/absolute/path/to/CMMS_Import_Audit_Case/mcp-server/dist/index.js"]
    }
  }
}
```

Build the server first:

```bash
cd mcp-server
npm ci
npm run build
```

## Validate

```bash
cd mcp-server
npm run skill:check
```

The validator checks the frontmatter, the three tool names, the B-6059 / B-6036 evidence pair, the sample disclaimer, and the line-count bound. It is a structural check, not a model-quality benchmark.
