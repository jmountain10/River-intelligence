import datetime as dt, json, re, subprocess, tempfile
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
URL='https://www.orsanco.org/data/weekly-ohio-river-water-quality-report/'
MILES=['462.6','470.0','477.5']
def collect():
    r=requests.get(URL,timeout=40);r.raise_for_status()
    soup=BeautifulSoup(r.text,'html.parser'); candidates=[]
    for a in soup.select('a[href]'):
        url=urljoin(URL,a['href']); m=re.search(r'WQ[-_](\d{6})\.pdf(?:$|\?)',url,re.I)
        if m:
            try: candidates.append((dt.datetime.strptime(m[1],'%m%d%y').date(),url))
            except ValueError: pass
    if not candidates: raise ValueError('No recognized report links')
    date,url=max(candidates); r=requests.get(url,timeout=40);r.raise_for_status()
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'report.pdf';p.write_bytes(r.content)
        raw=subprocess.check_output(['pdftotext','-layout',str(p),'-'],text=True)
    # Require each mile to appear exactly once with a neighboring value in the report table.
    stations={}
    for mile in MILES:
        hits=re.findall(r'(?<![\d.])'+re.escape(mile)+r'\s+(NS|NA|[<>]?\s*\d[\d,]*(?:\.\d+)?\*?)(?=\s|$)',raw)
        if len(hits)!=1: stations[mile]={'status':'Unavailable — format not recognized'};continue
        token=hits[0].strip(); qualified=bool(re.search(r'[<>*]',token))
        if token in ('NS','NA'): stations[mile]={'status':'No sample' if token=='NS' else 'Unavailable'}
        elif qualified: stations[mile]={'status':'Qualified reading: '+token,'qualified':True}
        else: stations[mile]={'value':float(token.replace(',',''))}
    return {'report_date':date.isoformat(),'source':url,'stations':stations}
if __name__=='__main__':
    try: bacteria=collect()
    except Exception as e:
        print('Report retrieval failed:',e); bacteria={'stations':{},'error':str(e)}
    Path('water-quality.json').write_text(json.dumps({'checked_at':dt.datetime.now(dt.timezone.utc).isoformat(),'bacteria':bacteria,'cso':{'status':'unavailable'}},indent=2)+'\n')
