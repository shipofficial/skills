# ShipOfficial agent skills

Agent Skills (SKILL.md files) for ShipOfficial, packaged both as skills and as a Claude Code plugin.
Seven skills tell an AI agent how to connect one of the free ShipOfficial MCP servers, hosted or
self-hosted, and how to use its tools for common tasks. The `openapi-to-mcp` skill helps an agent
audit any OpenAPI spec for MCP readiness and context-window bloat and generate a curated MCP server.

## Install

As Agent Skills (Claude Code, Cursor, Codex and other agents that support the Agent Skills spec):

```bash
npx skills add shipofficial/skills
```

As a Claude Code plugin (this repository is also a plugin marketplace):

```text
/plugin install shipofficial --marketplace shipofficial/skills
```

Or, from a shell:

```bash
claude plugin marketplace add shipofficial/skills
claude plugin install shipofficial@shipofficial
```

Install a single skill:

```bash
npx skills add shipofficial/skills --skill billbee-mcp
```

List the skills in this repository without installing:

```bash
npx skills add shipofficial/skills --list
```

The skills follow the open [Agent Skills specification](https://agentskills.io/specification)
and work with agents that support it, including Claude Code, Cursor and Codex.

## Skills

| Skill | Server | Tools | Hosted endpoint |
|---|---|---|---|
| [openapi-to-mcp](skills/openapi-to-mcp/SKILL.md) | Audit an OpenAPI 3.x / Swagger 2.0 spec for MCP readiness and context cost, curate the tool list, generate a server with [mcpgen](https://github.com/shipofficial/mcpgen) or the free [Studio](https://shipofficial.dev/app/) | n/a (bundled local audit script) | n/a |
| [billbee-mcp](skills/billbee-mcp/SKILL.md) | [Billbee](https://github.com/shipofficial/billbee-mcp): orders, invoices, products, stock, customers, shipments | 21 | https://mcp.shipofficial.dev/billbee/mcp |
| [column-mcp](skills/column-mcp/SKILL.md) | [Column](https://github.com/shipofficial/column-mcp): bank accounts, counterparties, ACH, wire and book transfers | 22 | https://mcp.shipofficial.dev/column/mcp |
| [sevdesk-mcp](skills/sevdesk-mcp/SKILL.md) | [sevDesk](https://github.com/shipofficial/sevdesk-mcp): contacts, invoices, vouchers, bank transactions, products | 22 | https://mcp.shipofficial.dev/sevdesk/mcp |
| [increase-mcp](skills/increase-mcp/SKILL.md) | [Increase](https://github.com/shipofficial/increase-mcp): accounts, balances, transactions, ACH and wire transfers | 22 | https://mcp.shipofficial.dev/increase/mcp |
| [printful-mcp](skills/printful-mcp/SKILL.md) | [Printful](https://github.com/shipofficial/printful-mcp): catalog, sync products, orders, shipping rates, statistics | 21 | https://mcp.shipofficial.dev/printful/mcp |
| [together-mcp](skills/together-mcp/SKILL.md) | [Together AI](https://github.com/shipofficial/together-mcp): usage, fine-tunes, files, batch jobs, evaluations, deployments | 22 | https://mcp.shipofficial.dev/together/mcp |
| [flutterwave-mcp](skills/flutterwave-mcp/SKILL.md) | [Flutterwave](https://github.com/shipofficial/flutterwave-mcp): payments, refunds, settlements, payouts, wallet balances | 22 | https://mcp.shipofficial.dev/flutterwave/mcp |

A skill does not include the MCP server itself. Each skill explains two ways to connect
it: the hosted Streamable HTTP endpoint, or running the server locally from its GitHub
repository with uvx. You bring your own vendor API credentials.

## Safety defaults

Every server starts read-only. Write tools and destructive tools are opt-in, as
described in each skill. The skills tell the agent to confirm any write with the user
before making it.

## Unofficial

These are free, unofficial ShipOfficial connectors. They are not affiliated with or
endorsed by Billbee GmbH, Column, sevDesk GmbH, Increase, Printful, Together AI or
Flutterwave. Product names and trademarks belong to their owners.

## Links

- ShipOfficial: https://shipofficial.dev
- Source repositories: https://github.com/shipofficial

## License

MIT. See [LICENSE](LICENSE).
