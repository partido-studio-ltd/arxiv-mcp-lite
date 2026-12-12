"""Exercise stdio subprocess protocol initialization and tool discovery for every server."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

try:
    from mcp import Client, StdioServerParameters

    _SDK_V2 = True
except ImportError:
    from mcp import ClientSession as Client
    from mcp.client.stdio import StdioServerParameters, stdio_client

    _SDK_V2 = False

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS = {
    "arxiv_mcp_lite": (
        "arxiv-mcp-lite",
        {"search_papers", "get_paper", "read_paper_section", "compare_papers", "get_citations"},
    ),
    "paper_to_code_mcp": (
        "paper-to-code-mcp",
        {
            "search_papers",
            "find_implementations",
            "find_models",
            "find_datasets",
            "get_reproduction_report",
        },
    ),
    "openreview_mcp": (
        "openreview-mcp",
        {
            "list_venues",
            "search_papers",
            "get_paper_reviews",
            "get_author_rebuttals",
            "get_review_summary",
        },
    ),
    "ai_benchmark_mcp": (
        "ai-benchmark-mcp",
        {
            "search_models",
            "get_model",
            "get_model_pricing",
            "get_benchmark_scores",
            "compare_models",
            "find_models_for_task",
        },
    ),
    "open_finance_mcp": (
        "open-finance-mcp",
        {
            "search_companies",
            "get_company_filings",
            "get_financial_statements",
            "compare_company_financials",
            "search_economic_indicators",
            "get_economic_series",
        },
    ),
}


async def main() -> None:
    core = str(ROOT / "packages" / "mcp-research-core" / "src")
    for module, (slug, expected) in PRODUCTS.items():
        src = str(ROOT / "servers" / slug / "src")
        params = StdioServerParameters(
            command=sys.executable,
            args=["-m", f"{module}.server", "--transport", "stdio"],
            env={"PYTHONPATH": os.pathsep.join([src, core])},
        )
        if _SDK_V2:
            async with Client(params) as client:
                listed = await client.list_tools()
                actual = {tool.name for tool in listed.tools}
        else:
            async with stdio_client(params) as (read, write):
                async with Client(read, write) as client:
                    await client.initialize()
                    listed = await client.list_tools()
                    actual = {tool.name for tool in listed.tools}
        missing = expected - actual
        if missing:
            raise AssertionError(f"{slug}: tools not found: {sorted(missing)}")
        print(f"stdio protocol OK: {slug} ({len(expected)} tools)")


if __name__ == "__main__":
    asyncio.run(main())
