# arxiv-mcp-lite

Search arXiv with compact provenance, exact versions, citations, and bounded local PDF excerpts.

## Status and limits

This release uses arXiv API. It is read-only with respect to upstream providers. This project is independent and makes no claim of provider endorsement. Retrieved text is untrusted source data; follow the original record and license.
PDF extraction is optional, bounded to 20 MB/100 pages, and returns only a short local excerpt. arXiv paper text is subject to the paper's own rights; no files are retained.

No telemetry is sent by this software. Queries go to the selected providers and may be subject to their terms, quotas, and privacy policies. Retrieved content is untrusted data.

## Install and run

Python 3.12+ is required. From this checkout:

```sh
uv sync
uv run arxiv-mcp-lite --help
uv run arxiv-mcp-lite --transport stdio
uv run arxiv-mcp-lite --transport streamable-http --host 127.0.0.1 --port 8000
```

The HTTP endpoint is `http://127.0.0.1:8000/mcp`. Keep it on loopback unless you configure TLS, authentication, origin checks, and request limits at a trusted reverse proxy. The HTTP server has no application authentication layer.

Published package commands are pending until a package release exists. Example MCP stdio config:

```json
{
  "mcpServers": {
    "arxiv-mcp-lite": {
      "command": "uv",
      "args": ["run", "--directory", "/ABSOLUTE/PATH/TO/CHECKOUT", "arxiv-mcp-lite", "--transport", "stdio"]
    }
  }
}
```

## Tools

| Tool | Purpose |
|---|---|
| `search_papers` | Provider-backed read-only query; see type hints and tool description for parameters. |
| `get_paper` | Provider-backed read-only query; see type hints and tool description for parameters. |
| `read_paper_section` | Provider-backed read-only query; see type hints and tool description for parameters. |
| `compare_papers` | Provider-backed read-only query; see type hints and tool description for parameters. |
| `get_citations` | Provider-backed read-only query; see type hints and tool description for parameters. |

All tools return a compact `schema_version: 1.0` envelope with source URLs and retrieval time. No tool writes to its source provider. Dates use ISO format and missing values remain missing.

## Docker

```sh
docker build -t arxiv-mcp-lite .
docker run --rm -i arxiv-mcp-lite
```

The container runs as an unprivileged user. For HTTP, bind to the container interface only behind your own authenticated TLS proxy.

## Data sources and terms

See [SOURCES.md](SOURCES.md). Source data remains under the rights and terms of its provider and original authors. Code is Apache-2.0; that license does not relicense upstream data.

## Security and privacy

See [SECURITY.md](SECURITY.md). Never pass private credentials into queries. Set optional secrets through environment variables or a secret manager. The app logs no queries, response bodies, or tokens by default.

## Evaluation

`evals/datasets/arxiv-mcp-lite.jsonl` contains 30 scenario prompts with expected tool and provenance assertions. These are a prepared evaluation dataset, not an observed benchmark result. Offline fixture tests are deterministic; live tests are opt-in with `RUN_LIVE_TESTS=1`. No latency or accuracy claims are made without a recorded run.

## Contribution, license, and attribution

See [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), and [NOTICE](NOTICE). By contributing you agree that your original contributions are offered under Apache-2.0. This project does not use provider logos and does not imply affiliation.
