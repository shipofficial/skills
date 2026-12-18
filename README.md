# ShipOfficial agent skills

Agent Skills (SKILL.md files) for the free MCP servers maintained by ShipOfficial.
Each skill tells an AI agent how to connect one server, hosted or self-hosted, and how
to use its tools for common tasks.

## Install

```bash
npx skills add shipofficial/skills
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
