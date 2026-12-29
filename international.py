"""English and Japanese sealed references, without market prices."""
import json
from pathlib import Path
import re
from functools import lru_cache
from hashlib import sha256
from tempfile import NamedTemporaryFile
import time

import requests

from fetch import DATA, settings

PPT = 'https://www.pokemonpricetracker.com/api/v2/sealed-products'
CACHE = DATA / 'sealed-search'
LANGUAGES = {'EN': 'english', 'JP': 'japanese'}


def product_kind(title):
    text = title.lower().replace('-', ' ')
    if re.search(r'code card|digital|empty|sleeves|playmat|deck box|jumbo card|\[set of', text):
        return None
    for words, kind in (
        ('case', 'Case'), ('booster bundle display', 'Display Bundle'),
        ('elite trainer box', 'ETB'), ('ultra premium collection', 'Ultra Premium Collection'),
        ('booster box', 'Display'), ('booster display', 'Display'), ('booster bundle', 'Bundle'),
        ('3 pack', 'Tripack'), ('2 pack', 'Duopack'), ('blister', 'Blister'),
        ('sleeved booster', 'Blister'), ('mini tin', 'Mini Tin'), ('tin', 'Pokebox'),
        ('collection', 'Collection Box'), ('box', 'Collection Box'), ('booster pack', 'Booster'),
        ('deck', 'Other'), ('build & battle', 'Other'),
    ):
        if re.search(r'\b' + words + r'\b', text):
            return kind
    return None


def reference(pid, title, group, lang, sets, source):
    kind = product_kind(title)
    if not kind or not str(pid).isdigit():
        return None
    code, _, name = group.partition(': ')
    if lang == 'JP':
        series = 'jp/' + code.upper()
    else:
        name = (name or code).removeprefix('XY - ').removeprefix('EX ').removesuffix(' Base Set')
        series = sets.get(name.casefold(), '')
        series = {'Scarlet & Violet 151': 'sv3pt5', 'Pokemon GO': 'pgo',
                  'First Partner Collection 2026': 'me55'}.get(name, series)
    return dict(name=title, kind=kind, setid=series if series in sets.values() else '',
                lang=lang, keywords=group, provider=source,
                image=f'https://tcgplayer-cdn.tcgplayer.com/product/{pid}_in_400x400.jpg')


@lru_cache(maxsize=1)
def set_index():
    path = DATA / 'index.json'
    rows = json.loads(path.read_text()) if path.exists() else []
    return {s['id'] if s['id'].startswith('jp/') else s['name'].casefold(): s['id'] for s in rows}


@lru_cache(maxsize=1)
def local_products():
    products = {}
    for category, lang in ((3, 'EN'), (85, 'JP')):
        folder = DATA / 'photos'
        groups = folder / f'{category}_groups.json'
        if not groups.exists():
            continue
        for group in json.loads(groups.read_text()):
            path = folder / f"{category}_{group['groupId']}_products.json"
            if not path.exists():
                continue
            for pid, title in json.loads(path.read_text()):
                item = reference(pid, title, group['name'], lang, set_index(), 'TCGplayer')
                if item:
                    products[pid] = item
    return list(products.values())


def products():
    rows = local_products().copy()
    for path in CACHE.glob('*.json'):
        rows.extend(json.loads(path.read_text()))
    return rows


def search(query, lang):
    digest = sha256(f'{lang}:{query.casefold()}'.encode()).hexdigest()
    path = CACHE / (digest + '.json')
    if path.exists() and time.time() - path.stat().st_mtime < 86400:
        return json.loads(path.read_text())
    key = dict(settings()).get('pokemonpricetracker_api_key')
    if not key:
        raise ValueError('Missing Pokémon Price Tracker key')
    response = requests.get(PPT, params={'language': LANGUAGES[lang], 'search': query, 'limit': 5},
                            headers={'Authorization': 'Bearer ' + key}, timeout=(5, 15))
    response.raise_for_status()
    rows = []
    for item in response.json()['data']:
        product = reference(item['tcgPlayerId'], item['name'], item.get('setName') or '',
                            lang, set_index(), 'Price Tracker')
        if product:
            rows.append(product)
    CACHE.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile('w', dir=CACHE, delete=False) as temp:
        json.dump(rows, temp)
    Path(temp.name).replace(path)
    return rows


def annotate(lots):
    if not any(lot['lang'] in LANGUAGES and not lot.get('photo') for lot in lots):
        return
    index = {(p['lang'], p['setid'], p['name']): p for p in products()}
    for lot in lots:
        ref = index.get((lot['lang'], lot['setid'], lot['name']))
        if ref and not lot.get('photo'):
            lot['photo'] = dict(src=ref['image'], source=ref['provider'])
