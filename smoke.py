"""Real MCP client: discover tools and invoke them through stdio."""
import asyncio
import json
import os
from pathlib import Path
import sys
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

async def main():
    params = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name('server.py').resolve())], env={**os.environ})
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = {tool.name for tool in tools.tools}
            assert names == {'list_filings', 'financial_query'}, names
            print('Discovered:', sorted(names))
            metadata = unpack(await session.call_tool('list_filings', {}))
            assert any(p['ticker'] == 'AAPL' and p['fiscal_year'] == 2024 for p in metadata['available_pairs'])
            args = {'question':'What was Apple FY2024 revenue in USD millions?', 'tickers':['AAPL'], 'years':[2024]}
            result = unpack(await session.call_tool('financial_query', args))
            assert result['sources'] and result['citation_report']['all_citations_valid'] and result['citation_report']['has_citations']
            assert '391035' in result['answer'].replace(',', '').replace(' ', ''), result['answer']
            print('Answer:', result['answer'])
            print('Sources:', result['source_count'])
            invalid = await session.call_tool('financial_query', {**args, 'tickers':['INVALID']})
            assert invalid.isError, 'Unsupported ticker was accepted'
            print('MCP live smoke test passed.')

if __name__ == '__main__':
    asyncio.run(main())
