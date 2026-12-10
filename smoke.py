"""Real MCP client: discover tools and invoke them through stdio."""
import argparse
import asyncio
import json
import os
from pathlib import Path
import sys
import httpx
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def unpack(result):
    if result.isError:
        raise RuntimeError(str(result.content))
    structured = getattr(result, 'structuredContent', None)
    if isinstance(structured, dict):
        # Some SDK versions wrap generic dict output in a result property.
        return structured.get('result', structured)
    for item in result.content:
        if getattr(item, 'type', None) == 'text':
            try:
                data = json.loads(item.text)
                if isinstance(data, dict): return data.get('result', data)
            except ValueError:
                pass
    raise RuntimeError('No JSON tool result')

async def main(reference_api=None, expect_upstream_down=False):
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name('server.py').resolve())], env={**os.environ})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert names == {'list_filings', 'financial_query'}, names
            print('Discovered:', sorted(names))
            args = {
                'question': 'What was Apple FY2024 revenue in USD millions?',
                'tickers': ['AAPL'], 'years': [2024],
            }
            if expect_upstream_down:
                for name, arguments in [('list_filings', {}), ('financial_query', args)]:
                    result = await session.call_tool(name, arguments)
                    assert result.isError, f'{name} succeeded with unavailable upstream'
                print('Both MCP tools reported the unavailable upstream.')
                return
            metadata = unpack(await session.call_tool('list_filings', {}))
            assert any(p['ticker'] == 'AAPL' and p['fiscal_year'] == 2024 for p in metadata['available_pairs'])
            result = unpack(await session.call_tool('financial_query', args))
            assert result['sources'] and result['citation_report']['all_citations_valid'] and result['citation_report']['has_citations']
            assert '391035' in result['answer'].replace(',', '').replace(' ', ''), result['answer']
            assert result['citation_report']['numeric_grounding_passed']
            assert not result['citation_report']['answer_rejected']
            if reference_api:
                async with httpx.AsyncClient(base_url=reference_api, timeout=150, trust_env=False) as direct:
                    response = await direct.post('/query', json=args)
                    response.raise_for_status()
                    assert result == response.json(), 'MCP and direct API payloads differ'
                    print('MCP payload matches direct API, including citations and sources.')
            print('Answer:', result['answer'])
            print('Sources:', result['source_count'])
            invalid = await session.call_tool('financial_query', {**args, 'tickers':['INVALID']})
            assert invalid.isError, 'Unsupported ticker was accepted'
            print('MCP live smoke test passed.')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--reference-api', help='Direct RAG API URL for a full payload comparison')
    mode.add_argument('--expect-upstream-down', action='store_true')
    options = parser.parse_args()
    asyncio.run(main(options.reference_api, options.expect_upstream_down))
