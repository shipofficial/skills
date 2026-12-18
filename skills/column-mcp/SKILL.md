---
name: column-mcp
description: "Use the Column MCP server to inspect Column bank accounts, balances, account numbers, counterparties, entities and ACH, wire or book transfers. Use when the user asks about Column balances, ledger activity, a Column transfer or its status, counterparties, routing numbers, or reconciling Column accounts."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/column-mcp"
---

# Column MCP server

Column is a nationally chartered bank with a developer API for bank accounts, account
numbers, counterparties, and ACH, wire and book transfers. This skill tells an agent how
to connect the free Column MCP server maintained by ShipOfficial and how to use its 22
tools (15 read, 5 write, 2 destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Column.

## When to use

- The task involves Column bank accounts, balances or ledger activity.
- The task involves the status of a Column ACH, wire or book transfer.
- The task involves Column counterparties or account numbers.
- The task involves reconciling Column accounts or explaining balance changes.
- Skip it when the task is about a different product and none of the Column tools below
  apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `column_*` are available,
go to the workflows. Otherwise offer one of the two options below. Never ask the user to
paste a secret into the chat; ask them to put it in their client config or environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/column/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Column-Api-Key` | Column API key |

Column uses HTTP Basic auth with an empty username and the API key as the password; the
server handles this, so only the key is configured. Credentials are forwarded to the
vendor per request and are not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "column": {
      "url": "https://mcp.shipofficial.dev/column/mcp",
      "headers": {
        "X-Upstream-Column-Api-Key": "<COLUMN_API_KEY>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/column-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "column-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/column-mcp", "column-mcp"],
      "env": {
        "COLUMN_API_KEY": "<COLUMN_API_KEY>"
      }
    }
  }
}
```

The server starts read-only. Set `COLUMN_ENABLE_WRITES` to `1` to expose write tools,
and also `COLUMN_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Amounts are integers in the smallest currency unit (cents for USD). Convert before
  reporting to the user.
- Ids are opaque prefixed strings. List tools are cursor-paginated: pass the last id of
  a page as `starting_after` (or the first as `ending_before`) and set `limit`.
- If the user asks about a payment without naming the rail, start with
  `column_search_transfers`, which covers ACH, wire, book, check and realtime.
- Transfer-creating tools move real money in production. Prefer a Column sandbox key
  while testing.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Balance overview

1. Call `column_list_bank_accounts` (filter by `entity_id` or `currency_code` if given).
2. For each account of interest, call `column_get_bank_account` for available, pending
   and locked balances.
3. Report amounts converted from cents to the currency's major unit.

### 2. Reconcile an account

1. Find the `bank_account_id` with `column_list_bank_accounts`.
2. Call `column_list_bank_account_activities` with `effective_at_gte` and
   `effective_at_lte` for the period; page with `starting_after`.
3. Match unclear entries to transfers with `column_search_transfers` filtered by
   `bank_account_id` and date range.
4. Explain credits, debits and holds that changed the balance.

### 3. Trace a transfer

1. Call `column_search_transfers` with the account, counterparty, amount or date range.
2. Open the match with `column_get_ach_transfer` or `column_get_wire_transfer` for
   status and return info.
3. Use `column_list_events` with `object_ids` to see created, settled or returned
   events.

### 4. Prepare an ACH payment (write)

1. Confirm the user explicitly asked to send or pull the payment.
2. Check `column_list_counterparties` for the payee; verify the routing number with
   `column_get_institution`.
3. If the counterparty does not exist, confirm details, then create it with
   `column_create_counterparty` (needs writes enabled).
4. Restate amount (in cents), direction (`type` CREDIT or DEBIT), source account and
   counterparty, and get explicit confirmation before `column_create_ach_transfer`. Pass
   an `idempotency_key`.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `column_list_bank_accounts` | read | - | List bank accounts with balances, filtered by entity, status, type, currency or balance range. Use when: finding an account id or summing balances; use column_list_bank_account_activities for one account's ledger. |
| `column_get_bank_account` | read | `bank_account_id` | Get one bank account by id, including available, pending and locked balances and its default account number. |
| `column_list_bank_account_activities` | read | `bank_account_id` | List ledger activity (credits, debits, holds) on one bank account within an effective-date window. Use when: reconciling an account or explaining how a balance changed. |
| `column_list_account_numbers` | read | `bank_account_id` | List the account numbers (routing and account number pairs) attached to one bank account. |
| `column_list_counterparties` | read | - | List counterparties (external accounts you send money to or receive from), searchable by name, routing or account number. |
| `column_get_counterparty` | read | `counterparty_id` | Get one counterparty by id, including routing number, masked account number and wire details. |
| `column_get_institution` | read | `routing_number` | Look up a US bank by ABA routing number (name, address, supported payment rails). |
| `column_search_transfers` | read | - | Search transfers across every rail (ACH, wire, book, check, realtime) by account, counterparty, status, amount or date. Use when: the user asks about a payment but not which rail it used. |
| `column_list_ach_transfers` | read | - | List ACH transfers, filtered by bank account, counterparty, status, direction (is_incoming) or type (CREDIT or DEBIT). |
| `column_get_ach_transfer` | read | `ach_transfer_id` | Get one ACH transfer by id with its status, amounts, return info and effective date. |
| `column_list_wire_transfers` | read | - | List wire transfers filtered by bank account, counterparty, status or direction. |
| `column_get_wire_transfer` | read | `wire_transfer_id` | Get one wire transfer by id with status, amount, reference numbers and counterparty. |
| `column_list_entities` | read | - | List legal entities (persons and businesses) with their verification status; search by name. |
| `column_get_entity` | read | `entity_id` | Get one entity by id including verification status and associated details. |
| `column_list_events` | read | - | List API events (transfer created, settled, returned and so on), filterable by type or related object ids. |
| `column_create_counterparty` | write | `account_number`, `routing_number` | Save an external bank account (routing and account number) as a counterparty for later transfers. |
| `column_create_bank_account` | write | `entity_id` | Open a new bank account for an entity (checking-style account with its own balance). |
| `column_create_account_number` | write | `bank_account_id` | Create an additional account number on a bank account, for example to give one customer a dedicated number. |
| `column_create_book_transfer` | write | `amount`, `currency_code`, `receiver_bank_account_id`, `sender_bank_account_id` | Move money instantly between two Column bank accounts (sender and receiver). Amount in cents. |
| `column_create_ach_transfer` | write | `amount`, `bank_account_id`, `counterparty_id`, `currency_code`, `entry_class_code`, `type` | Originate an ACH credit (push) or debit (pull) between a bank account and a counterparty. Moves real money. |
| `column_cancel_ach_transfer` | destructive | `ach_transfer_id` | Cancel an ACH transfer that has not yet been sent to the network. Fails once submitted. |
| `column_delete_counterparty` | destructive | `counterparty_id` | Permanently delete a counterparty. Existing transfers stay in history but new transfers to it are impossible. |

## Links

- Server source and README: https://github.com/shipofficial/column-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/column/mcp
- ShipOfficial: https://shipofficial.dev
