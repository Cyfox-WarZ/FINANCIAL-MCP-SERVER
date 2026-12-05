import json
import httpx
import pytest
from pydantic import ValidationError
from backend import FinancialBackend, BackendError

pytestmark = pytest.mark.anyio

@pytest.fixture
def anyio_backend():
    return 'asyncio'

@pytest.fixture
async def setup():
    state = {'status':200,'timeout':False,'bad':False,'calls':0}
    def handler(request):
        state['calls'] += 1
        if state['timeout']: raise httpx.ReadTimeout('test')
        if state['status'] != 200: return httpx.Response(state['status'],json={'detail':'internal details'})
        if state['bad']: return httpx.Response(200,json={'unexpected':True})
        if request.url.path == '/metadata': return httpx.Response(200,json={'companies':{'AAPL':'Apple'},'available_pairs':[{'ticker':'AAPL','fiscal_year':2024}]})
        payload = json.loads(request.content)
        state['payload'] = payload
        return httpx.Response(200,json={'question':payload['question'],'answer':'391035 [S1]','sources':[{'page':1}],'source_count':1,'missing':[],'detected_metrics':['revenue'],'citation_report':{'has_citations':True,'all_citations_valid':True}})
    async with httpx.AsyncClient(base_url='http://test',transport=httpx.MockTransport(handler)) as client:
        yield FinancialBackend(client), state

async def test_list(setup):
    b,_=setup
    assert (await b.list_filings())['companies']=={'AAPL':'Apple'}

async def test_query_preserves_sources(setup):
    b,s=setup
    r=await b.financial_query(' Revenue? ',[' aapl ','AAPL'],[2024,2024])
    assert s['payload']=={'question':'Revenue?','tickers':['AAPL'],'years':[2024]}
    assert r['sources']==[{'page':1}] and r['citation_report']['all_citations_valid']

@pytest.mark.parametrize('question,tickers,years',[(' ',['AAPL'],[2024]),('x',[],[2024]),('x',['AAPL'],[]),('x',[' '],[2024])])
async def test_invalid(setup,question,tickers,years):
    b,s=setup
    with pytest.raises(ValidationError): await b.financial_query(question,tickers,years)
    assert s['calls']==0

async def test_unsupported(setup):
    b,s=setup; s['status']=422
    with pytest.raises(BackendError,match='Unsupported'): await b.financial_query('x',['INVALID'],[2024])

async def test_backend_error(setup):
    b,s=setup; s['status']=503
    with pytest.raises(BackendError,match='failed'): await b.list_filings()

async def test_timeout(setup):
    b,s=setup; s['timeout']=True
    with pytest.raises(BackendError,match='timed out'): await b.list_filings()

async def test_malformed(setup):
    b,s=setup; s['bad']=True
    with pytest.raises(BackendError,match='Unexpected'): await b.financial_query('x',['AAPL'],[2024])
