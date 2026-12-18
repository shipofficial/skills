---
name: together-mcp
description: "Use the Together AI MCP server to check Together AI account usage and billing, fine-tuning jobs and their events, uploaded files, batch jobs, evaluations and dedicated deployments. Use when the user asks about Together AI spend, a stuck or failed fine-tune, batch job status, evaluation results, or deployment logs. Inference tools also run chat completions, embeddings and reranking."
license: MIT
compatibility: "Requires an MCP client (Claude, Cursor, Codex, VS Code or similar) that can connect a remote Streamable HTTP server or run a local stdio server with uvx."
metadata:
  author: ShipOfficial
  version: "1.0.0"
  mcp-server: "https://github.com/shipofficial/together-mcp"
---

# Together AI MCP server

Together AI hosts open-source models for inference, fine-tuning, batch processing and
dedicated deployments. This skill tells an agent how to connect the free Together AI MCP
server maintained by ShipOfficial and how to use its 22 tools (15 read, 5 write, 2
destructive) correctly.

> Unofficial: this is a free ShipOfficial connector. It is not affiliated with or
> endorsed by Together AI.

## When to use

- The task involves Together AI billing or usage for a month.
- The task involves Together AI fine-tuning jobs, checkpoints or failure reasons.
- The task involves Together AI batch, evaluation or file status.
- The task involves Together AI dedicated deployment status or logs.
- Skip it when the task is about a different product and none of the Together AI tools
  below apply; say so instead of guessing.

## Setup

Check whether the server is already connected: if tools named `together_*` are
available, go to the workflows. Otherwise offer one of the two options below. Never ask
the user to paste a secret into the chat; ask them to put it in their client config or
environment.

### Option A: hosted endpoint (no install)

Streamable HTTP endpoint: `https://mcp.shipofficial.dev/together/mcp`

Send the user's own credentials as request headers on every call:

| Header | Value |
|---|---|
| `X-Upstream-Together-Api-Key` | Together AI API key |

Together AI authenticates with a bearer API key. Credentials are forwarded to the vendor
per request and are not stored or logged by ShipOfficial.

Example client config (remote server with headers):

```json
{
  "mcpServers": {
    "together": {
      "url": "https://mcp.shipofficial.dev/together/mcp",
      "headers": {
        "X-Upstream-Together-Api-Key": "<TOGETHER_AI_API_KEY>"
      }
    }
  }
}
```

The hosted endpoint is read-only by default. To expose write tools, also send the header
`X-MCP-Enable-Writes` with value `1`; destructive tools additionally need the header
`X-MCP-Enable-Destructive` with value `1`.

### Option B: self-hosted from GitHub

Source: https://github.com/shipofficial/together-mcp (MIT). The package is not published
on PyPI, so install it from the repository with `uvx`:

```json
{
  "mcpServers": {
    "together-mcp": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/shipofficial/together-mcp", "together-mcp"],
      "env": {
        "TOGETHER_API_KEY": "<TOGETHER_AI_API_KEY>"
      }
    }
  }
}
```

The server starts read-only. Set `TOGETHER_ENABLE_WRITES` to `1` to expose write tools,
and also `TOGETHER_ENABLE_DESTRUCTIVE` to `1` for destructive ones.

## Rules

- Model names look like `meta-llama/Llama-3.3-70B-Instruct-Turbo`. Fine-tune ids start
  with `ft-`, file ids with `file-`.
- Read tools are free. Inference and job tools (`together_create_chat_completion`,
  `together_create_embeddings`, `together_rerank_documents`,
  `together_create_fine_tune`, `together_create_batch`) consume paid credits and need
  writes enabled.
- File upload is not part of this server. A fine-tune or batch job needs a file id that
  was uploaded beforehand.
- `together_create_chat_completion` does not stream.
- Read tools work in the default mode. If a write or destructive tool is missing, tell
  the user which opt-in it needs; do not work around it.
- Before any write or destructive call, restate exactly what will change and get the
  user's explicit confirmation.
- Errors come back as JSON: `{"error": {"type", "message", "status", "hint",
  "retryable"}}`. Follow the hint; retry only when `retryable` is true.

## Workflows

### 1. Monthly spend

1. Call `together_get_whoami` to verify the key and get the organization id.
2. Call `together_get_billing_usage` with `month` (YYYY-MM) and `granularity` daily or
   monthly.
3. Summarize spend and which products drive cost.

### 2. Debug a fine-tune

1. Call `together_list_fine_tunes` to find the job, or use the ft- id given.
2. Call `together_get_fine_tune` for status, hyperparameters and files.
3. Call `together_list_fine_tune_events` for queued, training or error messages.
4. Call `together_list_fine_tune_checkpoints` if the user wants to deploy a specific
   step.

### 3. Track a batch job

1. Call `together_list_batches` or `together_get_batch` with the id.
2. Report status and progress counts, and the output or error file ids.
3. Use `together_get_file` to inspect those files' metadata.

### 4. Debug a deployment

1. Call `together_list_deployments` to find the deployment.
2. Call `together_get_deployment` for status and replica states.
3. Call `together_get_deployment_logs` (optionally `replica_id` or `revision`) and
   summarize errors.

## Tool reference

| Tool | Tier | Required parameters | What it does |
|---|---|---|---|
| `together_get_whoami` | read | - | Return the account and organization the API key belongs to. Use when: verifying credentials or finding the organization id used by billing tools. |
| `together_get_billing_usage` | read | - | Get billed usage for a month (YYYY-MM) with optional daily or monthly granularity and pagination. Use when: the user asks what they spent or which products drive cost. |
| `together_list_fine_tunes` | read | - | List fine-tuning jobs with status, base model, output model name and creation time. |
| `together_get_fine_tune` | read | `id` | Get one fine-tuning job by id (ft-...), with status, hyperparameters, training files and resulting model. |
| `together_list_fine_tune_events` | read | `id` | List the progress events of one fine-tuning job (queued, training steps, completed or error messages). Use when: a fine-tune looks stuck or failed and you need the reason. |
| `together_list_fine_tune_checkpoints` | read | `id` | List the saved checkpoints of one fine-tuning job so a specific step can be deployed. |
| `together_list_files` | read | - | List uploaded files (training data, batch inputs and outputs) with size, purpose and processing status. |
| `together_get_file` | read | `id` | Get metadata for one uploaded file by id (file-...). |
| `together_list_batches` | read | - | List batch inference jobs with status, endpoint and progress counts. |
| `together_get_batch` | read | `id` | Get one batch job by id including status, input file id and output or error file ids. |
| `together_list_evaluations` | read | - | List model evaluation jobs, optionally filtered by status. |
| `together_get_evaluation_status` | read | `id` | Get the current status and results summary of one evaluation job. |
| `together_list_deployments` | read | - | List dedicated container deployments with status, image and replica counts. |
| `together_get_deployment` | read | `id` | Get one dedicated deployment by id with its configuration, status and replica states. |
| `together_get_deployment_logs` | read | `id` | Fetch recent logs of a deployment, optionally for one replica or revision. Use when: debugging a failing or crash-looping deployment. |
| `together_create_chat_completion` | write | `messages`, `model` | Run a chat completion on any Together-hosted model. Costs tokens. Streaming is disabled. |
| `together_create_embeddings` | write | `model`, `input` | Create vector embeddings for one string or a list of strings with an embedding model. |
| `together_rerank_documents` | write | `model`, `query`, `documents` | Rerank a list of documents by relevance to a query with a rerank model and return the top matches. |
| `together_create_batch` | write | `endpoint`, `input_file_id` | Start a batch inference job from an uploaded JSONL file of requests (about half the price of real-time calls). |
| `together_create_fine_tune` | write | `training_file`, `model` | Start a fine-tuning job on a base model with a training file id. Training is billed per token processed. |
| `together_cancel_fine_tune` | destructive | `id` | Cancel a running or queued fine-tuning job. Training progress beyond the last checkpoint is lost. |
| `together_delete_file` | destructive | `id` | Permanently delete an uploaded file. Jobs that reference it later will fail. |

## Links

- Server source and README: https://github.com/shipofficial/together-mcp
- Hosted endpoint: https://mcp.shipofficial.dev/together/mcp
- ShipOfficial: https://shipofficial.dev
