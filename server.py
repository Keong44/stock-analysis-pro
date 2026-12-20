import json, os, urllib.request, urllib.parse, re, statistics
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
ROOT=Path(__file__).parent

def get(url):
    req=urllib.request.Request(url,headers={'User-Agent':os.environ.get('SEC_USER_AGENT','Educational research contact admin@example.invalid')})
    with urllib.request.urlopen(req,timeout=25) as r: return json.load(r)

def research(query):
    companies=get('https://www.sec.gov/files/company_tickers.json')
    q=query.strip().upper(); rows=list(companies.values())
    matches=[x for x in rows if x['ticker']==q] or [x for x in rows if q in x['title'].upper()]
    if len(matches)!=1: raise ValueError('Enter an exact US ticker. Matches: '+', '.join(x['ticker'] for x in matches[:10]))
    c=matches[0]; cik=str(c['cik_str']).zfill(10); url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json'; facts=get(url)['facts']['us-gaap']
    def series(tags):
        for tag in tags:
            entries=facts.get(tag,{}).get('units',{}).get('USD',[])
            annual={}
            for x in sorted(entries,key=lambda x:x.get('filed','')):
                if x.get('form') not in ('10-K','10-K/A') or not x.get('start'): continue
                from datetime import date
                if not 350 <= (date.fromisoformat(x['end'])-date.fromisoformat(x['start'])).days <= 380: continue
                annual[x['end']]={'year':x['end'],'value':x['val'],'filed':x.get('filed'),'accession':x.get('accn')}
            if annual:return [annual[k] for k in sorted(annual)[-5:]]
        return []
    data={'Revenue':series(['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','SalesRevenueNet']),'Net income':series(['NetIncomeLoss','ProfitLoss']),'Operating cash flow':series(['NetCashProvidedByUsedInOperatingActivities']),'Capital expenditure':series(['PaymentsToAcquirePropertyPlantAndEquipment']),'Dividends paid':series(['PaymentsOfDividends','PaymentsOfDividendsCommonStock'])}
    return {'company':c['title'],'ticker':c['ticker'],'source':url,'data':data}
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(ROOT/'public'),**kw)
    def do_GET(self):
        p=urllib.parse.urlparse(self.path)
        if p.path!='/api/research':return super().do_GET()
        try:
            q=urllib.parse.parse_qs(p.query).get('q',[''])[0]
            if not q.strip() or len(q)>100:raise ValueError('Enter a company or ticker')
            result=research(q); status=200
        except Exception as e:result={'error':str(e)};status=502
        body=json.dumps(result).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
if __name__=='__main__':ThreadingHTTPServer(('0.0.0.0',int(os.getenv('PORT','8000'))),Handler).serve_forever()
