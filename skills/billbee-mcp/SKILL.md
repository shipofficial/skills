---
name: billbee-mcp
description: "Use the Billbee MCP server to look up and manage Billbee multichannel orders, invoices, products, stock, customers and shipments. Use when the user asks about Billbee orders, a shop or marketplace order number, Billbee invoices, product stock or SKUs, shipments and tracking, or order states."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/billbee-mcp"
---

# Billbee MCP server

Billbee is a multichannel e-commerce back office for orders, invoices, products, stock,
customers and shipments. This skill tells an agent how to connect the free Billbee MCP
server maintained by ShipOfficial and how to use its 21 tools (15 read, 4 write, 2
destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Billbee GmbH.

## When to use

- The task involves Billbee orders, invoices, products, stock, customers or shipments.
- The task involves a shop or marketplace order number that lives in Billbee.
- The task involves SKU, EAN or stock questions about Billbee products.
- The task involves recording tracking numbers or changing order states in Billbee.
- Skip it when the task is about a different product and none of the Billbee tools below
  apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `billbee_*` are available,
go to the workflows. Otherwise offer one of the two options below. Never ask the user to
paste a secret into the chat; ask them to put it in their client config or environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/billbee/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Billbee-Username` | Billbee login username |
| `X-Upstream-Billbee-Api-Password` | Billbee API password |
| `X-Upstream-Billbee-Api-Key` | Billbee API key |

Billbee needs three credentials: the account username, the API password and the API key.
Credentials are forwarded to the vendor per request and are not stored or logged by
ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "billbee": {
      "url": "https://mcp.shipofficial.dev/billbee/mcp",
      "headers": {
        "X-Upstream-Billbee-Username": "<BILLBEE_LOGIN_USERNAME>",
        "X-Upstream-Billbee-Api-Password": "<BILLBEE_API_PASSWORD>",
        "X-Upstream-Billbee-Api-Key": "<BILLBEE_API_KEY>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/billbee-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "billbee-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/billbee-mcp", "billbee-mcp"],
      "env": {
        "BILLBEE_USERNAME": "<BILLBEE_LOGIN_USERNAME>",
        "BILLBEE_API_PASSWORD": "<BILLBEE_API_PASSWORD>",
        "BILLBEE_API_KEY": "<BILLBEE_API_KEY>"
      }
    }
  }
}
```

The server starts read-only. Set `BILLBEE_ENABLE_WRITES` to `1` to expose write tools,
and also `BILLBEE_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Ids are Billbee internal numeric ids unless a tool says otherwise. A customer-facing
  shop order number is an external reference: resolve it with
  `billbee_find_order_by_external_ref`.
- Order states are numeric ids. Call `billbee_list_order_states` to translate them
  before filtering or changing a state.
- List tools are paginated with `page` (1-based) and `page_size` (max 250). Keep paging
  while a full page comes back.
- `billbee_get_product` takes `lookup_by` = `id` (default), `sku` or `ean` to say what
  the `id` parameter holds.
- `billbee_add_order_shipment` takes the tracking number in `shipping_id`; provider and
  carrier ids come from `billbee_list_shipping_providers`.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Find an order from a shop order number

1. If the user gives the shop or marketplace order number, call
   `billbee_find_order_by_external_ref` with `ext_ref`.
2. If the user gives a name, email or SKU instead, call `billbee_search` with `term` set
   to that value.
3. Call `billbee_get_order` with the Billbee internal id for items, buyer, addresses,
   payment and shipping info.
4. Call `billbee_list_shipments` with `order_id` to see shipments recorded for that
   order.

### 2. Daily order and shipment report

1. Call `billbee_list_orders` with `min_order_date` and `max_order_date` for the period;
   page through results.
2. Call `billbee_list_order_states` once and map each order's numeric state to its name.
3. Call `billbee_list_shipments` with `created_at_min` and `created_at_max` for the same
   period.
4. Summarize counts by state and list orders that have no shipment yet.

### 3. Check stock for a SKU

1. Call `billbee_get_product` with `id` set to the SKU and `lookup_by` set to `sku` (or
   `ean` for an EAN).
2. Report stock and prices from the response.
3. Only if the user explicitly asks to change stock: `billbee_update_product_stock` is
   destructive and overwrites quantities. Read the current quantity first, confirm the
   new value, and note it needs writes and destructive tools enabled.

### 4. Record a shipment (write)

1. Resolve the order's Billbee internal id (workflow 1).
2. Call `billbee_list_shipping_providers` to get provider and product ids if the user
   named a carrier.
3. Confirm order, tracking number and carrier with the user.
4. Call `billbee_add_order_shipment` with `id` and `shipping_id` (the tracking number).
   If the user also wants the state changed, call `billbee_update_order_state` with a
   `new_state_id` from `billbee_list_order_states`.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `billbee_list_orders` | read | - | List orders. Filter by order date range, modification date, shop, order state ids or tags. Use when: browsing or reporting on orders; use billbee_get_order for one order's full detail. |
| `billbee_get_order` | read | `id` | Get one order by its Billbee internal id, including items, buyer, addresses, payment and shipping info. |
| `billbee_find_order_by_external_ref` | read | `ext_ref` | Find one order by its external order number (the marketplace or shop order number a customer sees). |
| `billbee_list_invoices` | read | - | List invoices with optional invoice-date, pay-date, shop, state and tag filters. |
| `billbee_search` | read | - | Full-text search across products, customers and orders. Type is a list of entity types (product, order, customer). Use when: the user gives a name, email, SKU or order number and you need the matching Billbee id. |
| `billbee_list_products` | read | - | List products (articles) with pagination; optionally only those created after a date. |
| `billbee_get_product` | read | `id` | Get one product by Billbee id, SKU or EAN (set lookup_by accordingly), including stock and prices. |
| `billbee_list_customers` | read | - | List customers (name, email, number, addresses summary) page by page. |
| `billbee_get_customer` | read | `id` | Get one customer by Billbee customer id, including contact details and metadata. |
| `billbee_list_customer_orders` | read | `id` | List the orders placed by one customer (by Billbee customer id), paginated. |
| `billbee_list_shipments` | read | - | List shipments, filtered by creation date range, order id or shipping provider. |
| `billbee_list_shipping_providers` | read | - | List the shipping providers and their products configured in this Billbee account. |
| `billbee_list_order_states` | read | - | List all order states (numeric id to name). Use to interpret or filter order state ids. |
| `billbee_list_events` | read | - | List account events (order state changes, imports, etc.), optionally filtered by date, type or order. |
| `billbee_list_webhooks` | read | - | List the webhooks registered for this Billbee account. |
| `billbee_update_order_state` | write | `id` | Change the main state of one order (for example to shipped or paid). Get valid ids from billbee_list_order_states. |
| `billbee_add_order_tags` | write | `id` | Attach one or more tags to an order without removing existing tags. |
| `billbee_add_order_shipment` | write | `id` | Record a shipment (tracking number, provider, carrier) on an existing order. |
| `billbee_create_webhook` | write | `secret`, `web_hook_uri` | Register a webhook URL that Billbee calls on account events. Use billbee_list_webhooks first to avoid duplicates. |
| `billbee_update_product_stock` | destructive | - | Set or adjust the stock quantity of one product (by SKU or Billbee id) in a stock location. Overwrites the current quantity. |
| `billbee_delete_webhook` | destructive | `id` | Permanently delete one webhook registration by id. |

## Links

- Server source and README: https://github.com/shipofficial/billbee-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/billbee/mcp
- ShipOfficial: https://shipofficial.dev
