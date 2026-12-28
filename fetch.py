"""Refresh the local Cardex set index."""
import json
from pathlib import Path
from urllib.request import Request, urlopen

DATA = Path('data')
def settings():
    return [(k.strip(),v.strip().strip("'\"")) for line in Path('.env').read_text().splitlines()
            for k,sep,v in [line.partition('=')] if sep and not k.startswith('#')]

ERA_ALIASES = {
    'ポケモンカードゲーム MEGA':'Mega Evolution',
    'ポケモンカードゲーム スカーレット&バイオレット':'Scarlet & Violet',
    'S':'Sword & Shield', 'SM':'Sun & Moon', 'BW':'Black & White',
    'L':'HeartGold & SoulSilver', 'Pt':'Platinum', 'DP':'Diamond & Pearl',
    'ADV':'EX', 'PCG':'EX', 'e-Series':'E-Card',
    'ポケモンカード★neo':'Neo', 'ポケットモンスターカードゲーム':'Base',
}

def normalize(sets):
    for item in sets:
        label=item.get('era')
        item['era']=ERA_ALIASES.get(label,label or 'Unclassified')
    return sets

def refresh():
    DATA.mkdir(exist_ok=True)
    key = dict(settings())['cardex_api_key']
    sets = []
    for region in ('', 'jp/'):
        page = 1
        while True:
            request = Request(f'https://cardex-api.dev/api/{region}sets?pageSize=100&page={page}',
                              headers={'X-API-Key': key})
            with urlopen(request,timeout=30) as response:
                result = json.load(response)
            for item in result['items']:
                sets.append(dict(id=region+item['id'],name=item['name'],code=item.get('shortCode'),
                                 era=item.get('series'),date=(item.get('releaseDate') or '').replace('/','-'),logo=item.get('logoUrl')))
            if page >= result['totalPages']:
                break
            page += 1
    print(len(sets),'sets')
    temp = DATA / 'index.tmp'
    temp.write_text(json.dumps(normalize(sets)))
    temp.replace(DATA / 'index.json')

if __name__ == '__main__':
    refresh()
