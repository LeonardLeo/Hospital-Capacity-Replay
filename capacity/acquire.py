"""Discover official source links, without guessing filenames or publication dates."""
import argparse,json,re
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse,unquote
from urllib.request import build_opener, HTTPRedirectHandler, Request
from pathlib import Path

BASE='https://www.england.nhs.uk/statistics/statistical-work-areas/'
CATALOGUES={
 'winter-2024-25':BASE+'uec-sitrep/urgent-and-emergency-care-daily-situation-reports-2024-25/',
 'winter-2025-26':BASE+'uec-sitrep/urgent-and-emergency-care-daily-situation-reports-2025-26/',
 'beds-2024-25':BASE+'bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-2024-25/',
 'beds-2025-26':BASE+'bed-availability-and-occupancy/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports/critical-care-and-general-acute-beds-urgent-and-emergency-care-daily-situation-reports-25-26/'}
def allowed(url):
    u=urlparse(url);return u.scheme=='https' and u.hostname=='www.england.nhs.uk' and u.username is None and u.password is None and u.port in (None,443)
class Links(HTMLParser):
    def __init__(self,base):super().__init__();self.base=base;self.href=None;self.label=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.href=dict(attrs).get('href');self.label=[]
    def handle_data(self,data):
        if self.href:self.label.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.href:
            url=urljoin(self.base,self.href);label=' '.join(''.join(self.label).split())
            if allowed(url) and re.search(r'\.(?:csv|xlsx|zip)$',urlparse(url).path,re.I):self.links.append({'url':url,'label':label,'published_on':None})
            self.href=None

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed(newurl):raise ValueError('Unexpected redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def get(url,limit):
    if not allowed(url):raise ValueError('Only HTTPS NHS England sources allowed')
    with build_opener(SafeRedirect()).open(Request(url,headers={'User-Agent':'HospitalCapacityReplay research catalogue'}),timeout=60) as res:
        if not allowed(res.geturl()):raise ValueError('Unexpected redirect')
        raw=res.read(limit+1)
        if len(raw)>limit:raise ValueError('Response exceeds limit')
        return raw

def parse_catalogue(url,html):
    parser=Links(url);parser.feed(html)
    links=list({r['url']:r for r in parser.links}.values())
    challenge=any(marker in html.lower() for marker in ('verify that you', 'javascript is disabled', 'checking your browser', 'cf-challenge', 'enable javascript and then reload'))
    status='discovered' if links else 'verification challenge' if challenge else 'no download links found'
    return {'source':url,'links':links,'status':status}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',default='data/catalogue.json');p.add_argument('--require-links',action='store_true');a=p.parse_args();result={}
    for k,url in CATALOGUES.items():
        try:
            html=get(url,5_000_000).decode('utf-8');result[k]=parse_catalogue(url,html)
        except Exception as e:result[k]={'source':url,'status':'unavailable','error':str(e),'links':[]}
    Path(a.output).parent.mkdir(parents=True,exist_ok=True);Path(a.output).write_text(json.dumps(result,indent=2));print(json.dumps({k:{'status':v['status'],'links':len(v['links'])} for k,v in result.items()},indent=2))
    if a.require_links and not all(v['links'] for v in result.values()):raise SystemExit(2)
if __name__=='__main__':main()
