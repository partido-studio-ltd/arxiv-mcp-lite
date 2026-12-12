"""Evidence-first arXiv MCP server."""

from __future__ import annotations

import argparse
import asyncio
import io
import re
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Any

from mcp_research_core import MCPServer, envelope, request_text, run_server, source
from pypdf import PdfReader

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
server = MCPServer(
    "arxiv-mcp-lite",
    version="0.1.0",
    instructions="Read-only arXiv metadata and carefully bounded paper text extraction.",
)
_lock = asyncio.Lock()
_last_request = 0.0


def _escape_bibtex(value: str) -> str:
    return value.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


async def _atom(params: dict[str, Any]) -> list[dict[str, Any]]:
    global _last_request
    async with _lock:
        pause = 3.0 - (time.monotonic() - _last_request)
        if pause > 0:
            await asyncio.sleep(pause)
        import httpx

        async with httpx.AsyncClient(timeout=25) as client:
            response = await client.get(ARXIV_API, params=params)
            response.raise_for_status()
        _last_request = time.monotonic()
    root = ET.fromstring(response.content)
    results = []
    for e in root.findall("a:entry", NS):
        ident = e.findtext("a:id", default="", namespaces=NS).rstrip("/").split("/abs/")[-1]
        results.append(
            {
                "arxiv_id": ident,
                "title": " ".join(e.findtext("a:title", default="", namespaces=NS).split()),
                "abstract": " ".join(e.findtext("a:summary", default="", namespaces=NS).split()),
                "authors": [
                    a.findtext("a:name", default="", namespaces=NS)
                    for a in e.findall("a:author", NS)
                ],
                "categories": [c.attrib.get("term") for c in e.findall("a:category", NS)],
                "published": e.findtext("a:published", default="", namespaces=NS),
                "updated": e.findtext("a:updated", default="", namespaces=NS),
                "doi": e.findtext("arxiv:doi", default=None, namespaces=NS),
                "abstract_url": e.findtext("a:id", default="", namespaces=NS),
                "pdf_url": next(
                    (
                        link.attrib["href"]
                        for link in e.findall("a:link", NS)
                        if link.attrib.get("title") == "pdf"
                    ),
                    None,
                ),
                "source_ids": [f"arxiv:{ident}"],
            }
        )
    return results


def _id(value: str) -> str:
    m = re.fullmatch(
        r"(?:https?://arxiv\.org/(?:abs|pdf)/)?(\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(v\d+)?(?:\.pdf)?",
        value.strip(),
    )
    if not m:
        raise ValueError(
            "arxiv_id must be a modern or legacy arXiv identifier, optionally with version"
        )
    return m.group(1) + (m.group(2) or "")


@server.tool()
async def search_papers(
    query: str,
    categories: list[str] | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    sort: str = "relevance",
    limit: int = 10,
    cursor: int = 0,
) -> dict[str, Any]:
    """Search arXiv metadata. Query is literal words (not advanced syntax); cursor is a zero-based offset; limit is 1-50."""
    if not query.strip() or len(query) > 500 or not 1 <= limit <= 50 or cursor < 0:
        raise ValueError("query must be 1-500 characters; limit 1-50; cursor nonnegative")
    if sort not in {"relevance", "submitted", "updated"}:
        raise ValueError("sort must be relevance, submitted, or updated")
    for date in (date_from, date_to):
        if date:
            datetime.strptime(date, "%Y-%m-%d")
    if date_from and date_to and date_from > date_to:
        raise ValueError("date_from must not follow date_to")
    terms = [f"all:{query.strip()}"]
    if categories:
        terms.append("(" + " OR ".join(f"cat:{c}" for c in categories) + ")")
    if date_from or date_to:
        lo = date_from or "0000-01-01"
        hi = date_to or "9999-12-31"
        terms.append(f"submittedDate:[{lo.replace('-', '')}0000 TO {hi.replace('-', '')}2359]")
    data = await _atom(
        {
            "search_query": " AND ".join(terms),
            "start": cursor,
            "max_results": limit,
            "sortBy": {
                "relevance": "relevance",
                "submitted": "submittedDate",
                "updated": "lastUpdatedDate",
            }[sort],
            "sortOrder": "descending",
        }
    )
    return envelope(data, [source("arxiv", ARXIV_API)])


@server.tool()
async def get_paper(arxiv_id: str) -> dict[str, Any]:
    """Fetch verified metadata for an exact arXiv ID/version; never substitutes the latest version."""
    ident = _id(arxiv_id)
    data = await _atom({"id_list": ident, "max_results": 1})
    if not data:
        return envelope(
            [],
            [source("arxiv", f"https://arxiv.org/abs/{ident}", ident)],
            ["No matching record was returned."],
        )
    return envelope(
        data,
        [
            source(
                "arxiv",
                data[0]["abstract_url"],
                ident,
                license_note="Metadata from arXiv API; article text remains subject to its own license.",
            )
        ],
    )


@server.tool()
async def compare_papers(arxiv_ids: list[str], fields: list[str] | None = None) -> dict[str, Any]:
    """Compare source-backed metadata for at most five exact arXiv IDs; this tool does not infer scientific conclusions."""
    if not 2 <= len(arxiv_ids) <= 5:
        raise ValueError("arxiv_ids must contain 2-5 IDs")
    ids = [_id(x) for x in arxiv_ids]
    allowed = {"abstract", "categories", "published", "title", "authors", "doi"}
    chosen = fields or ["abstract", "categories", "published"]
    if not set(chosen) <= allowed:
        raise ValueError(f"fields must be drawn from {sorted(allowed)}")
    records = await _atom({"id_list": ",".join(ids), "max_results": len(ids)})
    return envelope(
        [{k: v for k, v in r.items() if k in {"arxiv_id", "title", *chosen}} for r in records],
        [source("arxiv", ARXIV_API)],
    )


@server.tool()
async def get_citations(arxiv_ids: list[str], format: str = "bibtex") -> dict[str, Any]:
    """Generate BibTeX or CSL-JSON entries from verified arXiv metadata (maximum ten records)."""
    if not 1 <= len(arxiv_ids) <= 10 or format not in {"bibtex", "csl-json"}:
        raise ValueError("provide 1-10 IDs and format bibtex or csl-json")
    ids = [_id(x) for x in arxiv_ids]
    records = await _atom({"id_list": ",".join(ids), "max_results": len(ids)})
    if format == "csl-json":
        data: list[Any] = [
            {
                "id": r["arxiv_id"],
                "type": "article-journal",
                "title": r["title"],
                "author": [{"literal": n} for n in r["authors"]],
                "issued": {
                    "date-parts": [
                        [
                            int(r["published"][:4]),
                            int(r["published"][5:7]),
                            int(r["published"][8:10]),
                        ]
                    ]
                },
                "URL": r["abstract_url"],
                "archive": "arXiv",
                "archive_location": r["arxiv_id"],
            }
            for r in records
        ]
    else:
        data = []
        for r in records:
            key = re.sub(
                r"\W+",
                "",
                (r["authors"][0].split()[-1] if r["authors"] else "arxiv")
                + r["published"][:4]
                + r["arxiv_id"].split(".")[0],
            )
            data.append(
                f"@misc{{{key},\n  title = {{{_escape_bibtex(r['title'])}}},\n  author = {{{' and '.join(_escape_bibtex(a) for a in r['authors'])}}},\n  year = {{{r['published'][:4]}}},\n  eprint = {{{r['arxiv_id']}}},\n  archivePrefix = {{arXiv}},\n  url = {{{r['abstract_url']}}}\n}}"
            )
    return envelope(data, [source("arxiv", ARXIV_API)])


@server.tool()
async def read_paper_section(arxiv_id: str, section: str, max_chars: int = 8000) -> dict[str, Any]:
    """Extract a bounded section excerpt from a public arXiv PDF; no PDF is retained and article licensing still applies."""
    if not 1 <= max_chars <= 8000 or not section.strip() or len(section) > 100:
        raise ValueError("section required; max_chars must be 1-8000")
    ident = _id(arxiv_id)
    content = await request_text(f"https://export.arxiv.org/pdf/{ident}", max_bytes=20_000_000)
    reader = PdfReader(io.BytesIO(content), strict=False)
    if len(reader.pages) > 100:
        raise ValueError("PDF exceeds the 100-page extraction limit")
    pages = [(i + 1, (p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    headings = []
    for i, body in pages:
        for line in body.splitlines():
            line = line.strip()
            if re.match(r"^(\d+(\.\d+)*\s+)?[A-Z][A-Za-z :,-]{2,90}$", line):
                headings.append({"page": i, "text": line})
    found = next(
        (
            (i, body)
            for i, body in pages
            if any(section.casefold() in line.casefold() for line in body.splitlines())
        ),
        None,
    )
    if not found:
        return envelope(
            {
                "available": False,
                "requested_section": section,
                "headings": headings[:100],
                "page_range": None,
                "quality": "heading_not_found",
            },
            [source("arxiv", f"https://arxiv.org/abs/{ident}", ident)],
            ["PDF text is not redistributed; this local extraction is a short excerpt only."],
        )
    i, body = found
    excerpt = body[:max_chars]
    return envelope(
        {
            "available": True,
            "requested_section": section,
            "text": excerpt,
            "page_range": [i, i],
            "quality": "heuristic_text_extraction",
            "truncated": len(body) > len(excerpt),
        },
        [source("arxiv", f"https://arxiv.org/abs/{ident}", ident)],
        ["PDF text is not redistributed; confirm the paper license before reuse."],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="arXiv MCP Lite")
    parser.add_argument("--version", action="version", version="0.1.0")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    run_server(
        server, transport=args.transport, host=args.host, port=args.port, log_level=args.log_level
    )


if __name__ == "__main__":
    main()
