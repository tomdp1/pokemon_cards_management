import re
import json
from google.oauth2.service_account import Credentials
from google.auth.transport.requests import AuthorizedSession
from fetch import DATA, settings

def download():
    credentials=Credentials.from_service_account_file('google_key.json',scopes=['https://www.googleapis.com/auth/spreadsheets.readonly'])
    session=AuthorizedSession(credentials)
    sheet=next(v for k,v in settings() if k=='google_api_url' and re.fullmatch('[a-zA-Z0-9_-]{20,}',v))
    base='https://sheets.googleapis.com/v4/spreadsheets/'+sheet
    meta=session.get(base,params={'fields':'sheets(properties(title))'},timeout=30)
    if not meta.ok:
        raise SystemExit(meta.status_code)
    names=[s['properties']['title'] for s in meta.json()['sheets']]
    tabs=[t for t in names if t.strip().lower() in ('achats','ventes','produit list')]
    print(tabs)
    if len(tabs)!=3:
        print([t for t in names if any(k in t.lower() for k in ['achat','vent','prod'])])
        return
    response=session.get(base+'/values:batchGet',params={'ranges':["'"+t+"'" for t in tabs],'valueRenderOption':'UNFORMATTED_VALUE','dateTimeRenderOption':'SERIAL_NUMBER'},timeout=60)
    if not response.ok:
        raise SystemExit(response.status_code)
    rows={k.strip():v['values'] for k,v in zip(tabs,response.json()['valueRanges'])}
    DATA.mkdir(exist_ok=True)
    (DATA/'google.json').write_text(json.dumps(rows))
    for k,v in rows.items():
        print(k,len(v),v[0])

if __name__=='__main__':
    download()
