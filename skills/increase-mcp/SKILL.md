---
name: increase-mcp
description: "Use the Increase MCP server to inspect Increase bank accounts, balances, account numbers, entities, transactions, pending and declined transactions, and ACH, wire or account transfers. Use when the user asks about Increase balances, reconciling Increase accounts, why a transaction was declined, or the status of an Increase transfer."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/increase-mcp"
---

# Increase MCP server

Increase is a banking API for accounts, account numbers, transactions, and ACH, wire,
check and book transfers. This skill tells an agent how to connect the free Increase MCP
server maintained by ShipOfficial and how to use its 22 tools (15 read, 5 write, 2
destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Increase.

## When to use

- The task involves Increase accounts, balances or account numbers.
- The task involves Increase transactions, pending holds or declined transactions.
- The task involves the status of an Increase ACH, wire or account transfer.
- The task involves reconciling or reporting on Increase accounts.
- Skip it when the task is about a different product and none of the Increase tools
  below apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `increase_*` are
available, go to the workflows. Otherwise offer one of the two options below. Never ask
the user to paste a secret into the chat; ask them to put it in their client config or
environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/increase/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Increase-Api-Key` | Increase API key |

Increase authenticates with a bearer API key. Credentials are forwarded to the vendor
per request and are not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "increase": {
      "url": "https://mcp.shipofficial.dev/increase/mcp",
      "headers": {
        "X-Upstream-Increase-Api-Key": "<INCREASE_API_KEY>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/increase-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "increase-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/increase-mcp", "increase-mcp"],
      "env": {
        "INCREASE_API_KEY": "<INCREASE_API_KEY>"
      }
    }
  }
}
```

The server starts read-only. Set `INCREASE_ENABLE_WRITES` to `1` to expose write tools,
and also `INCREASE_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Amounts are integers in the smallest currency unit (cents for USD).
- Ids look like `account_xxx` and are opaque strings.
- List tools are cursor-paginated: pass `next_cursor` from the previous response as
  `cursor`, with `limit` (max 100).
- Use sandbox credentials while testing. Self-hosted, point `INCREASE_BASE_URL` at
  `https://sandbox.increase.com`.
- Money-moving tools (`increase_create_*_transfer`) need writes enabled;
  `increase_close_account` is permanent.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Balance check

1. Call `increase_list_accounts` to find the account id.
2. Call `increase_get_account_balance` with `account_id` (add `at_time` for a past
   balance).
3. Call `increase_list_pending_transactions` with `account_id` to explain the gap
   between current and available balance.

### 2. Reconcile a period

1. Call `increase_list_transactions` with `account_id`, `created_at_after` and
   `created_at_before`; page with `cursor`.
2. Open unclear items with `increase_get_transaction` for category and source object.
3. Tie transfers to `increase_list_ach_transfers`, `increase_list_wire_transfers` or
   `increase_list_account_transfers`.
4. Use `increase_list_events` with `associated_object_id` for the event trail.

### 3. Explain declined transactions

1. Call `increase_list_declined_transactions` with `account_id` and the date range.
2. Group by decline reason and report counts and amounts in major units.

### 4. Send an ACH payment (write)

1. Confirm the user explicitly asked to send it.
2. Find or create the destination with `increase_list_external_accounts` or
   `increase_create_external_account`.
3. Restate amount in cents, direction (positive credit, negative debit), source and
   destination; get explicit confirmation.
4. Call `increase_create_ach_transfer`, preferring `require_approval` true. Track it
   with `increase_get_ach_transfer`.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `increase_list_accounts` | read | - | List bank accounts, optionally filtered by entity, program or status (open or closed). Use when: finding an account id or reviewing all accounts; use increase_get_account_balance for the live balance. |
| `increase_get_account` | read | `account_id` | Get one bank account by id (name, status, currency, entity, interest settings). |
| `increase_get_account_balance` | read | `account_id` | Get the current and available balance of one account in cents, optionally as of a past time. Use when: the user asks how much money is in an account. |
| `increase_list_account_numbers` | read | - | List account and routing number pairs, optionally for one account or status. |
| `increase_list_external_accounts` | read | - | List saved external (counterparty) bank accounts used as transfer destinations, optionally by routing number or status. |
| `increase_list_entities` | read | - | List legal entities (people and companies) that own accounts, filtered by status or validation status. |
| `increase_list_transactions` | read | - | List posted transactions, newest first. Filter by account, date range or category (e.g. ach_transfer_intention, card_settlement). Use when: reconciling or reporting; use increase_list_pending_transactions for holds not yet posted. |
| `increase_get_transaction` | read | `transaction_id` | Get one posted transaction with its amount, description, category and source object. |
| `increase_list_pending_transactions` | read | - | List pending transactions (holds that reduce available balance but have not posted), optionally by account or status. |
| `increase_list_declined_transactions` | read | - | List declined transactions (failed card authorizations, rejected ACH debits) with the decline reason. |
| `increase_list_ach_transfers` | read | - | List outbound ACH transfers filtered by account, external account, status or creation time. |
| `increase_get_ach_transfer` | read | `ach_transfer_id` | Get one outbound ACH transfer with its status, amount, destination and settlement/return details. |
| `increase_list_wire_transfers` | read | - | List outbound domestic wire transfers filtered by account, external account, status or creation time. |
| `increase_list_account_transfers` | read | - | List internal transfers between Increase accounts (book transfers), filtered by account or status. |
| `increase_list_events` | read | - | List API events (such as a transfer being created or settled), filterable by category or related object id. |
| `increase_create_account` | write | `name` | Open a new bank account for an entity. Provide a name and the owning entity_id. |
| `increase_create_account_number` | write | `account_id`, `name` | Create a new account and routing number pair on an account, for example to give a payer a dedicated number. |
| `increase_create_external_account` | write | `account_number`, `description`, `routing_number` | Save an external bank account (routing and account number) as a reusable transfer destination. |
| `increase_create_account_transfer` | write | `account_id`, `amount`, `description`, `destination_account_id` | Move money between two Increase accounts instantly. Amount is in cents. Set require_approval true to hold for review. |
| `increase_create_ach_transfer` | write | `account_id`, `amount`, `company_name`, `individual_name` | Send an outbound ACH transfer (credit if amount is positive, debit if negative) to an external account or routing and account number. Moves real money. |
| `increase_cancel_ach_transfer` | destructive | `ach_transfer_id` | Cancel an ACH transfer that is still pending approval or not yet submitted to the network. Fails once submitted. |
| `increase_close_account` | destructive | `account_id` | Permanently close a bank account. The balance must be zero and the closure cannot be undone. |

## Links

- Server source and README: https://github.com/shipofficial/increase-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/increase/mcp
- ShipOfficial: https://shipofficial.dev
