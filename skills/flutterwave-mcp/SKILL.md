---
name: flutterwave-mcp
description: "Use the Flutterwave MCP server to verify Flutterwave payments, list transactions, refunds, settlements, subscriptions, payouts and beneficiaries, and check wallet balances. Use when the user asks whether a Flutterwave payment succeeded, why a payment failed, what was settled to their bank, payout status, subscription status, or wallet balances."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/flutterwave-mcp"
---

# Flutterwave MCP server

Flutterwave is an African payments platform for card, bank transfer and mobile money
collections, payouts, wallets and settlements. This skill tells an agent how to connect
the free Flutterwave MCP server maintained by ShipOfficial and how to use its 22 tools
(15 read, 5 write, 2 destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Flutterwave.

## When to use

- The task involves verifying a Flutterwave payment by id or tx_ref.
- The task involves Flutterwave transactions, refunds or failed payments.
- The task involves Flutterwave settlements, payouts or beneficiaries.
- The task involves Flutterwave subscriptions or wallet balances.
- Skip it when the task is about a different product and none of the Flutterwave tools
  below apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `flutterwave_*` are
available, go to the workflows. Otherwise offer one of the two options below. Never ask
the user to paste a secret into the chat; ask them to put it in their client config or
environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/flutterwave/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Flutterwave-Secret-Key` | Flutterwave v3 secret key |

Flutterwave authenticates with the v3 secret key (FLWSECK-...). Test-mode keys hit
sandbox data automatically. Credentials are forwarded to the vendor per request and are
not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "flutterwave": {
      "url": "https://mcp.shipofficial.dev/flutterwave/mcp",
      "headers": {
        "X-Upstream-Flutterwave-Secret-Key": "<FLUTTERWAVE_V3_SECRET_KEY>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/flutterwave-mcp (MIT). The package is not
published on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "flutterwave-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/flutterwave-mcp", "flutterwave-mcp"],
      "env": {
        "FLUTTERWAVE_SECRET_KEY": "<FLUTTERWAVE_V3_SECRET_KEY_FLWSECK->"
      }
    }
  }
}
```

The server starts read-only. Set `FLUTTERWAVE_ENABLE_WRITES` to `1` to expose write
tools, and also `FLUTTERWAVE_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Amounts are in major currency units (500 means NGN 500, not kobo). Currencies are ISO
  codes such as NGN, KES, GHS, USD.
- A transaction has a numeric id (used by verify and events tools) and a merchant
  reference called `tx_ref`.
- List endpoints are page-numbered (`page`=1, 2, ...). Date filters use YYYY-MM-DD.
- Bank codes for payouts come from `flutterwave_list_banks` with the country code (NG,
  GH, KE, UG, ZA, TZ).
- Payout, refund and plan tools move or commit money and need writes enabled.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Confirm a payment before fulfillment

1. If the numeric id is known, call `flutterwave_verify_transaction` with `id`; if only
   the merchant reference is known, call `flutterwave_verify_transaction_by_reference`
   with `tx_ref`.
2. Check status, amount and currency against what the order expects.
3. If it failed, call `flutterwave_list_transaction_events` with the numeric id to
   explain why.

### 2. Collections report

1. Call `flutterwave_list_transactions` with `from`, `to`, and optionally `currency` or
   `status`; page through results.
2. Call `flutterwave_list_refunds` to net out refunds.
3. Summarize counts and amounts by status and currency.

### 3. Settlement check

1. Call `flutterwave_list_settlements` with `from` and `to`.
2. Call `flutterwave_get_settlement` for gross amount, fees, net amount and covered
   transactions.

### 4. Prepare a payout (write)

1. Confirm the user explicitly asked to pay someone.
2. Get the bank code with `flutterwave_list_banks` for the country.
3. Call `flutterwave_resolve_bank_account` with `account_number` and `account_bank` and
   show the account holder name.
4. Check funds with `flutterwave_get_wallet_balance` for the currency.
5. Restate recipient, amount (major units) and currency, get explicit confirmation, then
   call `flutterwave_create_transfer` with a unique `reference`.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `flutterwave_list_transactions` | read | - | List payments received, filtered by date range (from, to), merchant reference (tx_ref), currency or status. Use when: reporting on collections or finding a payment by reference; use flutterwave_verify_transaction to confirm one payment. |
| `flutterwave_verify_transaction` | read | `id` | Verify a transaction by its numeric id and get its final status, amount, currency and customer. The source of truth before fulfilling an order. |
| `flutterwave_verify_transaction_by_reference` | read | - | Verify a transaction by your own reference (tx_ref) and get its final status, amount and currency. |
| `flutterwave_list_transaction_events` | read | `id` | Show the timeline of events for one transaction (initiated, OTP, charged, failed) to explain why a payment failed. |
| `flutterwave_list_refunds` | read | - | List refunds with their status, amount and the transaction they belong to. |
| `flutterwave_list_settlements` | read | - | List settlements (payouts of collected funds to your bank), by date range or subaccount. |
| `flutterwave_get_settlement` | read | `id` | Get one settlement with its gross amount, fees, net amount and the transactions it covers. |
| `flutterwave_list_subscriptions` | read | - | List card subscriptions (recurring charges), filterable by customer email, plan, status or due dates. |
| `flutterwave_list_transfers` | read | - | List payouts (transfers) filtered by status, reference or date range. |
| `flutterwave_get_transfer` | read | `id` | Get one payout by id with its status, amount, fee, recipient and failure reason. |
| `flutterwave_list_beneficiaries` | read | - | List saved payout beneficiaries (bank account, bank code, name). |
| `flutterwave_get_wallet_balances` | read | - | Get available and ledger balances for every currency wallet. Use when: the user asks how much money they have. |
| `flutterwave_get_wallet_balance` | read | `currency` | Get the available and ledger balance of one currency wallet (for example NGN or USD). |
| `flutterwave_list_banks` | read | `country` | List supported banks and their codes for a country (NG, GH, KE, UG, ZA, TZ). Codes are needed to create transfers. |
| `flutterwave_resolve_bank_account` | read | `account_number`, `account_bank` | Look up the account holder name for a bank account number and bank code before sending money. |
| `flutterwave_create_transfer` | write | `account_bank`, `account_number`, `amount`, `currency` | Send a payout to a bank account. Moves real money from your wallet. Reference must be unique per transfer. |
| `flutterwave_retry_transfer` | write | `id` | Retry a failed payout by id. Only failed transfers can be retried. |
| `flutterwave_create_beneficiary` | write | `account_number`, `account_bank`, `beneficiary_name` | Save a bank account as a payout beneficiary for later transfers. |
| `flutterwave_create_refund` | write | `id` | Refund a successful transaction fully (omit amount) or partially (amount in major units). |
| `flutterwave_create_payment_plan` | write | `amount`, `name`, `interval` | Create a recurring payment plan (amount, name, interval such as monthly, duration in cycles) that customers can subscribe to. |
| `flutterwave_cancel_subscription` | destructive | `id` | Deactivate a customer subscription so no further recurring charges are made. |
| `flutterwave_delete_beneficiary` | destructive | `id` | Permanently delete a saved payout beneficiary. |

## Links

- Server source and README: https://github.com/shipofficial/flutterwave-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/flutterwave/mcp
- ShipOfficial: https://shipofficial.dev
