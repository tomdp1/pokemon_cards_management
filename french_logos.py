"""Refresh French set metadata and locally cached logos from TCGdex."""
import json
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import requests
from PIL import Image

def tcgdex_id(key):
    special={'me55':'30th','cel25c':'cel25cc','rsv10pt5':'sv10.5w','zsv10pt5':'sv10.5b',
             'pgo':'swsh10.5','swsh12pt5':'swsh12.5','sm75':'sm7.5','swsh35':'swsh3.5'}
    match=re.fullmatch(r'(sv|me)(\d{1,2})(pt5)?',key)
    if key in special:
        return special[key]
    if match:
        return match[1]+match[2].zfill(2)+('.5' if match[3] else '')
    return key

def download(pair):
    key, url = pair
    path=Path('static/set-logos')/f'fr-{key}.webp'
    if path.exists():
        return
    try:
        res=requests.get(url+'.png',timeout=14)
        res.raise_for_status()
        with Image.open(BytesIO(res.content)) as im:
            im.thumbnail((300,150))
            im.convert('RGBA').save(path,quality=92)
    except OSError as exc:
        print(key,exc)

if __name__=='__main__':
    from main import connect,app
    db=connect(app.config['DATABASE'])
    used={r[0] for r in db.execute("SELECT setid FROM lots WHERE upper(lang)='FR' UNION SELECT setid FROM products WHERE upper(lang)='FR'")}
    cache=Path('data/fr-sets.json')
    if not cache.exists():
        res=requests.get('https://api.tcgdex.net/v2/fr/sets',timeout=20)
        res.raise_for_status()
        cache.write_bytes(res.content)
    french={s['id']:s for s in json.loads(cache.read_text())}
    names={}
    downloads=[]
    for s in json.loads(Path('data/index.json').read_text()):
        key=s['id']
        fr=french.get(tcgdex_id(key))
        if not fr or key.startswith('jp/'):
            continue
        names[key]=fr['name']
        if key in used:
            url=fr.get('logo') or {'me6':'https://www.pokecardex.com/assets/images/logos/DLR','me55':'https://assets.tcgdex.net/fr/me/30th/logo'}.get(key)
            if url:downloads.append((key,url))
    names.update(svp='Promos Écarlate et Violet',swshp='Promos Épée et Bouclier',mep='Promos Méga-Évolution')
    Path('series_fr.json').write_text(json.dumps(names,ensure_ascii=False,indent=2)+'\n')
    Path('static/set-logos').mkdir(exist_ok=True)
    with ThreadPoolExecutor(4) as pool:list(pool.map(download,downloads))
    print('Missing',used-names.keys())
