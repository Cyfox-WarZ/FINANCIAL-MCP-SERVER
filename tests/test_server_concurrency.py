import asyncio
import json
import os
import sys
import time
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_server_responsive_during_slow_query():
    started = threading.Event()
    release = threading.Event()

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers["Content-Length"])
            payload = json.loads(self.rfile.read(length))

            started.set()
            release.wait(timeout=12)

            result = {
                "question": payload["question"],
                "answer": "391035 [S1]",
                "sources": [{"page": 1}],
                "source_count": 1,
                "missing": [],
                "detected_metrics": ["revenue"],
                "citation_report": {
                    "has_citations": True,
                    "all_citations_valid": True,
                },
            }

            body = json.dumps(result).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(
        target=httpd.serve_forever, daemon=True
    )
    thread.start()

    server = Path(__file__).resolve().parents[1] / "server.py"

    params = StdioServerParameters(
        command=sys.executable,
        args=[str(server)],
        env={
            **os.environ,
            "FINANCIAL_API_URL":
                f"http://127.0.0.1:{httpd.server_port}",
        },
    )

    try:
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                slow = asyncio.create_task(
                    session.call_tool(
                        "financial_query",
                        {
                            "question": "Apple revenue?",
                            "tickers": ["AAPL"],
                            "years": [2024],
                        },
                    )
                )

                try:
                    assert await asyncio.to_thread(
                        started.wait, 5
                    ), "Upstream request never started"

                    t = time.perf_counter()

                    tools = await asyncio.wait_for(
                        session.list_tools(), timeout=2
                    )

                    elapsed = (time.perf_counter() - t) * 1000

                    assert not slow.done()
                    assert len(tools.tools) == 2

                    print(
                        f"\nTool discovery during blocked "
                        f"query: {elapsed:.2f} ms"
                    )
                finally:
                    release.set()

                result = await asyncio.wait_for(slow, timeout=5)
                assert not result.isError

    finally:
        release.set()
        await asyncio.to_thread(httpd.shutdown)
        httpd.server_close()
        thread.join(timeout=2)
