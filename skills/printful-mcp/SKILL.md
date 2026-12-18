---
name: printful-mcp
description: "Use the Printful MCP server to browse the Printful catalog, store sync products, warehouse stock, orders, shipping rates, cost estimates and store statistics. Use when the user asks about Printful products or variants, print-on-demand orders and their status, shipping costs, order cost estimates, or Printful sales and profit."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/printful-mcp"
---

# Printful MCP server

Printful is a print-on-demand and fulfillment service: a catalog of blank products,
per-store sync products (your designs on catalog variants), and orders that Printful
prints and ships. This skill tells an agent how to connect the free Printful MCP server
maintained by ShipOfficial and how to use its 21 tools (14 read, 5 write, 2 destructive)
correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Printful.

## When to use

- The task involves Printful catalog products, variants, sizes or colors.
- The task involves Printful store sync products or warehouse stock.
- The task involves Printful order status, drafts or shipments.
- The task involves Printful shipping rates, cost estimates or store statistics.
- Skip it when the task is about a different product and none of the Printful tools
  below apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `printful_*` are
available, go to the workflows. Otherwise offer one of the two options below. Never ask
the user to paste a secret into the chat; ask them to put it in their client config or
environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/printful/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Printful-Api-Token` | Printful API token |

Printful authenticates with a bearer API token. Credentials are forwarded to the vendor
per request and are not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "printful": {
      "url": "https://mcp.shipofficial.dev/printful/mcp",
      "headers": {
        "X-Upstream-Printful-Api-Token": "<PRINTFUL_API_TOKEN>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/printful-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "printful-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/printful-mcp", "printful-mcp"],
      "env": {
        "PRINTFUL_API_TOKEN": "<PRINTFUL_API_TOKEN>"
      }
    }
  }
}
```

The server starts read-only. Set `PRINTFUL_ENABLE_WRITES` to `1` to expose write tools,
and also `PRINTFUL_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Catalog products and variants have numeric ids; sync products and variants are the
  store's own listings.
- If the token is account-level, pass `x_pf_store_id` (from `printful_get_stores`) on
  store-scoped tools. Store-level tokens do not need it.
- `printful_get_order` accepts a Printful id or an external id prefixed with @ (for
  example `@my-order-123`).
- Orders are created as drafts: `printful_create_order` never confirms. A draft is
  charged and sent to production only by `printful_confirm_order`.
- Lists use `offset` and `limit` (max 100).
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Check an order

1. If the user gives a store order id, call `printful_get_order` with @ plus that id;
   otherwise use the Printful id.
2. If the id is unknown, call `printful_list_orders` with a `status` filter and match
   it.
3. Report status, items, costs and shipments.

### 2. Quote an order before placing it

1. Pick the product: `printful_list_catalog_categories`,
   `printful_list_catalog_products`, then `printful_get_catalog_product` for variant
   ids.
2. Call `printful_calculate_shipping_rates` with `recipient` and `items`.
3. Call `printful_estimate_order_costs` with the same `recipient` and `items`.
4. Present item, shipping and tax costs. Do not create an order unless asked.

### 3. Create a draft order (write)

1. Run the quote workflow and get the user's approval of the costs.
2. Call `printful_create_order` with `recipient` (name, address1, city, country_code
   required; state_code for US, CA, AU) and `items` (variant_id or sync_variant_id,
   quantity).
3. Show the draft with `printful_get_order`.
4. Call `printful_confirm_order` only after the user approved the estimated costs of
   this exact draft; it charges the account.

### 4. Store performance

1. Get the store id with `printful_get_stores` if the token is account-level.
2. Call `printful_get_statistics` with `date_from`, `date_to` and `report_types`
   (comma-separated).
3. Summarize sales, costs and profit for the period.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `printful_get_stores` | read | - | List the stores connected to the account (id, name, type). Use these ids as x_pf_store_id on store-scoped tools. |
| `printful_list_catalog_products` | read | - | List Printful's blank catalog products (t-shirts, mugs, posters, ...), optionally by category id. Use when: choosing a base product for a new design. |
| `printful_get_catalog_product` | read | `id` | Get one catalog product with all its variants (sizes, colors), prices, print areas and availability. |
| `printful_get_catalog_variant` | read | `id` | Get one catalog variant by variant id (size and color) with price, stock status and its product. |
| `printful_list_catalog_categories` | read | - | List catalog categories (id, title, parent) to filter catalog products. |
| `printful_list_sync_products` | read | - | List the store's sync products (designs on catalog items), optionally by status or category. |
| `printful_get_sync_product` | read | `id` | Get one sync product with its sync variants, retail prices, SKUs and print files. |
| `printful_list_warehouse_products` | read | - | List products stored in Printful warehouses, searchable by name, with stock quantities. |
| `printful_get_statistics` | read | `date_from`, `date_to`, `report_types` | Get store statistics (sales, costs, profit) for a date range. report_types lists which reports to return. |
| `printful_list_orders` | read | - | List orders, optionally by status (draft, pending, inprocess, fulfilled, canceled, ...), with offset and limit. |
| `printful_get_order` | read | `id` | Get one order by Printful id or by external id prefixed with @ (for example @my-order-123), with items, costs and shipments. |
| `printful_estimate_order_costs` | read | `recipient`, `items` | Estimate item, shipping and tax costs for an order without creating it. Same input as printful_create_order. |
| `printful_calculate_shipping_rates` | read | `recipient`, `items` | Get available shipping methods and prices for a recipient address and a list of items. |
| `printful_get_file` | read | `id` | Get one file from the Printful file library by id (status, preview URL, dimensions). |
| `printful_add_file` | write | `url` | Add a design file to the Printful file library from a public URL and get its file id for use in order items. |
| `printful_create_order` | write | `recipient`, `items` | Create a DRAFT order (recipient, items, optional shipping method). It is not charged or produced until printful_confirm_order. |
| `printful_confirm_order` | write | `id` | Confirm a draft order so Printful charges the account and sends it to production. Spends money. |
| `printful_create_sync_product` | write | `sync_product`, `sync_variants` | Create a product in the store by placing design files on catalog variants (sync_product plus sync_variants). |
| `printful_update_sync_variant` | write | `id` | Update one sync variant's retail price, sku or print files. |
| `printful_cancel_order` | destructive | `id` | Cancel an order that is still draft or not yet in production. |
| `printful_delete_sync_product` | destructive | `id` | Permanently delete a sync product and all its sync variants from the store. |

## Links

- Server source and README: https://github.com/shipofficial/printful-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/printful/mcp
- ShipOfficial: https://shipofficial.dev
