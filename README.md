🚀 **[Open the live Streamlit demo](https://financial-rag-engine-u8pxfc6k7dcqjjshxkjgwp.streamlit.app/)**

# Financial MCP Server

A local Model Context Protocol (MCP) stdio adapter for the [Financial RAG Engine](https://github.com/Cyfox-WarZ/FINANCIAL-RAG-ENGINE/tree/streamlit-deployment). Calls the Redis API gateway at port 8001 by default, or the original FastAPI at port 8000. Does not load models or index files itself.

## Tools

- `list_filings()`: available companies and fiscal-year pairs.
- `financial_query(question, tickers, years)`: full upstream answer, evidence, citation report, missing pairs and detected metrics. The adapter validates input shape and the upstream enforces supported scope. An unsupported scope, unavailable upstream, or response above the 100 KiB limit becomes an MCP tool error.

## Run (Windows PowerShell)

Start the RAG API and optionally its Redis gateway first. Then:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe smoke.py
```

The official Python MCP SDK v1 API (`FastMCP`) is selected deliberately. The live smoke client spawns the server, initializes the session, discovers both tools, requests metadata and an Apple FY2024 revenue answer, and verifies an invalid ticker fails. If bypassing the Redis gateway, set `$env:FINANCIAL_API_URL='http://127.0.0.1:8000'` before running. Optional `FINANCIAL_API_TIMEOUT` (seconds, default 150).

To configure a compatible local MCP host, use its stdio configuration with the absolute path to `.venv\Scripts\python.exe` as command and absolute path to `server.py` as the sole argument. Host configuration format varies. The server speaks protocol messages on stdout; it is not an interactive terminal program.

## Limitations

Local stdio only. No remote auth, deployment, arbitrary file access or independent retrieval. Source text and model answers are untrusted data. Citation IDs are preserved, not independently verified for entailment. Adapter unit tests use mocked HTTP; actual MCP SDK and end-to-end execution require local dependency installation. 


## Verified results

On 2026-12-11, all 17 tests passed. A real stdio session discovered both tools and returned 15 company–year pairs. Through the real WSL Redis gateway, the Apple FY2024 query returned $391,035 million with four cited chunks. The complete MCP payload matched the direct FastAPI response. The unsupported-ticker request and both tools against an unavailable upstream returned MCP errors.

Use the running gateway URL as `FINANCIAL_API_URL` and point `--reference-api` at the direct RAG API for the same-payload assertion. Use `--expect-upstream-down` in a separate run with an intentionally unavailable local upstream.

```powershell
.\.venv\Scripts\python.exe smoke.py --reference-api http://127.0.0.1:8000
```

The statement-reconstruction follow-up verified both Microsoft FY2024
queries through the same stdio `financial_query` tool and real Redis
gateway. Operating cash flow returned $118,548 million with citations to
PDF pages 221, 222, and 232. Total assets returned $512,163 million with
citations to pages 201 and 209. Both deterministic payloads matched the
direct API at RAG revision `5b4addb`. The 17-test suite passed again.
[RAG review results](https://github.com/Cyfox-WarZ/FINANCIAL-RAG-ENGINE/pull/1)

## Integrated architecture

MCP Client -> Financial MCP Server -> Redis API Cache -> Financial RAG Engine

The adapter reuses the existing retrieval and caching services
without duplicating models or financial index files.

## Related projects

- [Financial RAG Engine](https://github.com/Cyfox-WarZ/FINANCIAL-RAG-ENGINE)
- [Redis API Cache](https://github.com/Cyfox-WarZ/REDIS-API-CACHE)

## v1.1.0 - Reliability Upgrade

- Asynchronous MCP tools and HTTP backend.
- Concurrent tool discovery remains responsive during a blocked financial query.
- Actual stdio concurrency regression test.
- 100 KiB serialized financial response limit without silent citation truncation.
- 14 passing automated tests, up from 10.

The response limit is application-defined and does not limit the initial HTTP download.
The server remains a local stdio integration rather than a remotely deployed service.

## v1.2.0 - Response budget

Financial query results are limited to 100 KiB of serialized
JSON. Oversized responses return a tool error instead of
silently truncating evidence. The limit applies after HTTP
response parsing.

17 tests passed, including response-size boundary checks.
