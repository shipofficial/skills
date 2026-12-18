---
name: sevdesk-mcp
description: "Use the sevDesk MCP server to work with sevDesk contacts, invoices, orders, credit notes, vouchers, bank accounts, bank transactions and products. Use when the user asks about sevDesk invoices or open items, unpaid or overdue invoices, matching bank transactions to invoices, expenses and receipts, customer records, or product stock in sevDesk."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/sevdesk-mcp"
---

# sevDesk MCP server

sevDesk is German online accounting software for contacts, invoices, orders, credit
notes, vouchers (receipts), bank accounts and transactions, and products. This skill
tells an agent how to connect the free sevDesk MCP server maintained by ShipOfficial and
how to use its 22 tools (15 read, 5 write, 2 destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by sevDesk GmbH.

## When to use

- The task involves sevDesk invoices, open items, reminders or credit notes.
- The task involves unpaid, overdue or partly paid sevDesk invoices.
- The task involves matching sevDesk bank transactions to invoices.
- The task involves sevDesk contacts, vouchers (receipts), expenses or product stock.
- Skip it when the task is about a different product and none of the sevDesk tools below
  apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `sevdesk_*` are available,
go to the workflows. Otherwise offer one of the two options below. Never ask the user to
paste a secret into the chat; ask them to put it in their client config or environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/sevdesk/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Sevdesk-Api-Token` | sevDesk API token |

sevDesk authenticates with an API token sent as the Authorization header; the server
handles the header format. Credentials are forwarded to the vendor per request and are
not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "sevdesk": {
      "url": "https://mcp.shipofficial.dev/sevdesk/mcp",
      "headers": {
        "X-Upstream-Sevdesk-Api-Token": "<SEVDESK_API_TOKEN>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/sevdesk-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "sevdesk-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/sevdesk-mcp", "sevdesk-mcp"],
      "env": {
        "SEVDESK_API_TOKEN": "<SEVDESK_API_TOKEN>"
      }
    }
  }
}
```

The server starts read-only. Set `SEVDESK_ENABLE_WRITES` to `1` to expose write tools,
and also `SEVDESK_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Ids are integers. Dates are dd.mm.yyyy or ISO timestamps; `start_date` and `end_date`
  filters take timestamps.
- Invoice status codes: 50 deactivated recurring, 100 draft, 200 open or due, 750
  partially paid, 1000 paid.
- Invoice types: RE regular, WKR recurring, SR cancellation, MA reminder, TR partial, AR
  advance, ER final.
- A voucher is a bookkeeping receipt (incoming or outgoing).
- Invoices created with status 200 count as sent and cannot be freely edited.
  `sevdesk_send_invoice_email` sends a real email to the customer.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. List open and overdue invoices

1. Call `sevdesk_list_invoices` with `status` 200 for open or due invoices (750 for
   partially paid).
2. Optionally narrow with `start_date`, `end_date` or `contact_id`.
3. For one invoice, call `sevdesk_get_invoice` and `sevdesk_list_invoice_positions` for
   line items.
4. Resolve contact ids to names with `sevdesk_get_contact`.

### 2. Match incoming payments to invoices

1. Call `sevdesk_list_bank_accounts` to get check account ids.
2. Call `sevdesk_list_bank_transactions` with `is_booked` false and `only_credit` true.
3. For each transaction, look for an invoice with a matching amount or invoice number
   via `sevdesk_list_invoices` (`invoice_number`) or the payee name.
4. Report likely matches and unmatched transactions; do not change anything unless
   asked.

### 3. Customer history

1. Find the contact with `sevdesk_list_contacts` (`customer_number`) or by name.
2. Call `sevdesk_get_contact` for details.
3. Call `sevdesk_list_invoices`, `sevdesk_list_orders` and `sevdesk_list_credit_notes`
   with `contact_id`.

### 4. Draft an invoice (write)

1. Find the contact with `sevdesk_list_contacts`; if missing, create it with
   `sevdesk_create_contact` after confirmation (category 3 customer, 2 supplier).
2. Confirm line items, prices and tax with the user.
3. Call `sevdesk_create_invoice` with status 100 (draft) unless the user explicitly
   wants an open invoice (200).
4. Send it with `sevdesk_send_invoice_email` only after the user approved recipient,
   subject and text.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `sevdesk_list_contacts` | read | - | List customers and suppliers. Filter by customer number; depth 1 also returns contact persons of organizations. Use when: finding a contact id from a customer number; use sevdesk_get_contact for one contact's full record. |
| `sevdesk_get_contact` | read | `contact_id` | Get one contact by id with name, category, addresses, customer number and payment defaults. |
| `sevdesk_get_next_customer_number` | read | - | Get the next free customer number for creating a new contact. |
| `sevdesk_list_invoices` | read | - | List invoices filtered by status, invoice number, date range or contact id. Use when: finding unpaid invoices (status 200), invoices of one customer, or an invoice by its number. |
| `sevdesk_get_invoice` | read | `invoice_id` | Get one invoice by id with totals, status, dates, tax rule and contact. |
| `sevdesk_list_invoice_positions` | read | `invoice_id` | List the line items (positions) of one invoice with quantity, price, tax rate and name. |
| `sevdesk_list_orders` | read | - | List orders and offers filtered by status, order number, date range or contact id. |
| `sevdesk_list_credit_notes` | read | - | List credit notes filtered by status, number, date range or contact id. |
| `sevdesk_list_vouchers` | read | - | List bookkeeping vouchers (receipts), filtered by status, credit/debit, text, date range or contact id. Use when: reviewing expenses or incoming invoices. |
| `sevdesk_get_voucher` | read | `voucher_id` | Get one bookkeeping voucher (receipt) by id with amounts, tax and supplier. |
| `sevdesk_list_bank_accounts` | read | - | List bank and cash accounts (check accounts) connected to sevDesk, with balances. |
| `sevdesk_list_bank_transactions` | read | - | List bank transactions filtered by bank account, booked status, date range, payee or credit/debit. Use when: matching payments to invoices; unbooked transactions need attention. |
| `sevdesk_get_bank_account_balance` | read | `check_account_id`, `date` | Get the balance of one bank account on a given date. |
| `sevdesk_list_products` | read | - | List products and services (parts), searchable by part number or name. |
| `sevdesk_get_product_stock` | read | `part_id` | Get the current stock quantity of one product by id. |
| `sevdesk_create_contact` | write | `category` | Create a customer or supplier. Organizations use name; people use surename and familyname. Category id 3 is customer, 2 supplier. |
| `sevdesk_create_product` | write | `name`, `part_number`, `stock`, `unity`, `tax_rate` | Create a product or service with name, part number, unit, tax rate and net or gross price. |
| `sevdesk_create_invoice` | write | `invoice`, `invoice_pos_save` | Create an invoice with line items for a contact. Creates a draft (status 100) or an open invoice (status 200). Use mapAll true. |
| `sevdesk_send_invoice_email` | write | `invoice_id`, `to_email`, `subject`, `text` | Email an invoice PDF to a recipient (also marks a draft as sent). Real email is sent to the customer. |
| `sevdesk_create_invoice_reminder` | write | `invoice_id` | Create a dunning reminder (Mahnung) for an overdue invoice and raise its dunning level. |
| `sevdesk_cancel_invoice` | destructive | `invoice_id` | Cancel an open invoice by issuing a cancellation invoice (Stornorechnung). Cannot be undone. |
| `sevdesk_delete_contact` | destructive | `contact_id` | Permanently delete a contact. Fails if documents reference it. |

## Links

- Server source and README: https://github.com/shipofficial/sevdesk-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/sevdesk/mcp
- ShipOfficial: https://shipofficial.dev
