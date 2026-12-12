# Security Policy

Report vulnerabilities privately through GitHub Security Advisories for `arxiv-mcp-lite`. Do not include secrets or sensitive provider data in public issues. Supported release: `0.1.x` while this project is pre-1.0. Threat model: malicious provider text, malformed network responses, oversized documents, leaked environment credentials, and accidental remote exposure. The code uses fixed provider hosts; the HTTP MCP listener has no built-in authentication and defaults to loopback.
