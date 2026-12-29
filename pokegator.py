"""French retail offers for the sealed catalogue. Prices are in euro cents."""
from datetime import datetime
from decimal import Decimal
import json
from pathlib import Path
from statistics import median
from tempfile import NamedTemporaryFile

import requests

from product_names import NAMES

URL = 'https://pokegator.fr/api/compare?catalog=1'
CACHE = Path('data/pokegator/offers.json')

# Produit List ID -> (Cardex set, package, one or more equivalent PokéGator IDs).
# For the following packages the source is a single item. Scale only these six.
TEN_PACKS = {
    101: ('sv8', 'Case', 'sv08:etb sv08:etb:pikachu'),
    109: ('sv8pt5', 'Display Bundle', 'sv08-5:bundle'),
    121: ('rsv10pt5', 'Display Bundle', 'sv10-5w:bundle'),
    122: ('zsv10pt5', 'Display Bundle', 'sv10-5b:bundle sv10-5b:bundle:vault'),
    130: ('me2', 'Case', 'me02:etb'),
    133: ('me2pt5', 'Display Bundle', 'me02-5:bundle'),
}

MATCHES = {
    **TEN_PACKS,
    58: ('swsh10', 'Pokebox', 'hors-extension:pokebox:divergentes-hisui-puissance-typhlosion hors-extension:pokebox:hisui-typhlosion'),
    63: ('sv1', 'ETB', 'sv01:etb:koraidon'),
    71: ('sv1', 'Display', 'sv01:display'),
    72: ('sv1', 'ETB', 'sv01:etb:miraidon'),
    73: ('sv2', 'ETB', 'sv02:etb sv02:etb:starters'),
    74: ('sv2', 'Display', 'sv02:display'),
    75: ('sv3', 'ETB', 'sv03:etb sv03:etb:salameche'),
    77: ('sv3', 'Display', 'sv03:display'),
    78: ('sv3', 'Tripack', 'sv03:tripack:tomberro sv03:tripack:tombero'),
    93: ('sv5', 'ETB', 'sv05:etb:fer'),
    94: ('sv5', 'Display', 'sv05:display'),
    95: ('sv6', 'ETB', 'sv06:etb'),
    96: ('sv6', 'Display', 'sv06:display'),
    97: ('sv6pt5', 'ETB', 'sv06-5:etb'),
    98: ('sv5', 'ETB', 'sv05:etb:eau-serpente'),
    99: ('sv6', 'Collection Box', 'sv01:coffret:superdofin'),
    100: ('sv6pt5', 'Collection Box', 'sv06-5:coffret:hyporoi'),
    106: ('sv8pt5', 'Tripack', 'sv08-5:tripack:autocollant-givrali sv08-5:tripack:autocollant-nymphali sv08-5:tripack:autocollant-phyllali'),
    107: ('sv8pt5', 'Tripack', 'sv08-5:tripack'),
    108: ('sv8pt5', 'ETB', 'sv08-5:etb sv08-5:etb:evoli'),
    110: ('sv7', 'Collection Box', 'hors-extension:coffret:obscure-puissance'),
    111: ('sv8pt5', 'Collection Box', 'sv08-5:coffret:classeur'),
    112: ('sv8pt5', 'Collection Box', 'sv08-5:coffret:surprise'),
    113: ('sv9', 'Display', 'sv09:display sv09:display:classique'),
    114: ('sv9', 'ETB', 'sv09:etb sv09:etb:zoroark'),
    116: ('sv10', 'ETB', 'sv10:etb sv10:etb:mewtwo'),
    117: ('sv10', 'Display', 'sv10:display'),
    118: ('sv9', 'Collection Box', 'sv09:coffret:nabil-zacian'),
    119: ('sv8pt5', 'Ultra Premium Collection', 'sv08-5:coffret:spc'),
    120: ('sv9', 'Collection Box', 'hors-extension:coffret:lilie hors-extension:coffret:brique-lait-lilie hors-extension:coffret:lilie-melofee'),
    123: ('zsv10pt5', 'ETB', 'sv10-5b:etb'),
    124: ('rsv10pt5', 'ETB', 'sv10-5w:etb'),
    125: ('me1', 'Display', 'me01:display'),
    126: ('me1', 'ETB', 'me01:etb:lucario'),
    127: ('me1', 'ETB', 'me01:etb:gardevoir'),
    128: ('me2', 'Display', 'me02:display'),
    129: ('me2', 'ETB', 'me02:etb'),
    131: ('me2', 'Ultra Premium Collection', 'me02:coffret_premium:dracaufeu me02:coffret_premium:dracaufeu-mega'),
    132: ('me2pt5', 'ETB', 'me02-5:etb'),
    134: ('me55', 'Case', 'me05-5-pp:coffret:1-serie'),
    135: ('me4', 'ETB', 'me04:etb'),
    136: ('me4', 'Display', 'me04:display'),
    146: ('me3', 'ETB', 'me03:etb'),
    149: ('me5', 'ETB', 'me05:etb'),
    150: ('me55', 'ETB', 'me05-5:etb'),
    151: ('me55', 'Collection Box', 'me05-5:coffret:figurine-mewtwo me05-5:coffret:figure-mewtwo'),
    152: ('me55', 'Collection Box', 'me05-5:coffret:figurine-mew me05-5:coffret:figure-mew'),
    153: ('me55', 'Collection Box', 'me05-5:coffret:metamorph me05-5:coffret_premium:metamorph'),
    155: ('me55', 'Collection Box', 'me05-5:coffret:classeur'),
    156: ('me55', 'Collection Box', 'me05-5:coffret:amphinobi me05-5:coffret:30a-amphinobi'),
    157: ('me55', 'Collection Box', 'me05-5:coffret:nymphali me05-5:coffret:30a-nymphali'),
    158: ('me55', 'Duopack', 'me05-5:duopack'),
    159: ('me55', 'Tripack', 'me05-5:tripack'),
    160: ('me55', 'Collection Box', 'me05-5:tripack:alola-autocollant-noadkoko-reajustable me05-5:tripack:noadkoko me05-5:tripack:alola-noadkoko'),
    161: ('me55', 'Collection Box', 'me05-5:tripack:autocollant-lucario me05-5:tripack:autocollant-lucario-reajustable me05-5:tripack:lucario'),
    162: ('me55', 'Ultra Premium Collection', 'me05-5:coffret_premium:mentali'),
    163: ('me6', 'Display', 'me06:display'),
    164: ('me6', 'ETB', 'me06:etb me06:etb:mega-rayquaza'),
}
PRODUCTS = {(NAMES[i].casefold(), series, kind.casefold()): i
            for i, (series, kind, _) in MATCHES.items()}


def offer_codes(codes):
    # PokéGator lists Vault separately. Keep any named artwork in the ID.
    for code in codes.split():
        yield code
        if code.endswith(':etb'):
            yield code + ':vault'
        elif ':etb:' in code:
            yield code + '-vault'


KINDS = {
    'etb': 'ETB', 'booster': 'Booster', 'blister': 'Blister', 'display': 'Display',
    'bundle': 'Bundle', 'carton': 'Case', 'tripack': 'Tripack', 'duopack': 'Duopack',
    'coffret': 'Collection Box', 'coffret_premium': 'Collection Box', 'pokebox': 'Pokebox',
    'mini_tin': 'Mini Tin', 'portfolio': 'Portfolio', 'demi_display': 'Half Display',
}
SPECIAL_SETS = {
    'me05.5': 'me55', 'me05.5-pp': 'me55', 'sv10.5w': 'rsv10pt5', 'sv10.5b': 'zsv10pt5',
    'swsh10.5': 'pgo', 'swsh3.5': 'swsh35', 'swsh4.5': 'swsh45',
    'sm3.5': 'sm35', 'sm7.5': 'sm75', 'hgssp': 'hsp',
}


def sealed_products(items):
    """Preserve local names when the supplier lists an equivalent SKU."""
    sets = json.loads(Path('series_fr.json').read_text())
    # Valuation proxies (Tomberro, individual boxes) are different products.
    known = {f'pokemon:sealed:{code}:fr': pid
             for pid, (_, _, codes) in MATCHES.items() if pid not in TEN_PACKS and pid not in (78, 134)
             for code in offer_codes(codes)}
    for sku, row in items.items():
        item = row['item']
        if not sku.startswith('pokemon:sealed:') or not item.get('name'):
            continue
        line = item.get('line_code') or ''
        series = SPECIAL_SETS.get(line, line.replace('sv0', 'sv').replace('me0', 'me').replace('.5', 'pt5'))
        kind = KINDS.get(item['product_type'], 'Other')
        name = item['name']
        if sku in known:
            pid = known[sku]
            series, kind, _ = MATCHES[pid]
            name = NAMES[pid]
        product = dict(name=name, kind=kind, lang='FR', setid=series if series in sets else '',
                       keywords=' '.join([item['name'], *(item.get('aliases') or [])]))
        if (item.get('image') or '').startswith('https://'):
            product['image'] = item['image']
        if item.get('catalog_status') == 'a_verifier':
            product['unverified'] = True
        yield sku, product


def summarize(catalog):
    rows = catalog['data']
    stamp = catalog['genere_a']
    filters = catalog['filters']
    if (not rows or len(rows) != catalog['total'] or filters['zone'] != 'FR_METRO'
            or filters['include_stale'] or not datetime.fromisoformat(stamp).tzinfo):
        raise ValueError('Unexpected PokéGator catalogue')
    items = {r['item']['item_id']: r for r in rows if r['item']['language'] == 'fr'}
    prices = {}
    sealed = dict(sealed_products(items))
    groups = {str(pid): list(offer_codes(codes)) for pid, (_, _, codes) in MATCHES.items()}
    for sku in sealed:
        groups[sku] = [sku.removeprefix('pokemon:sealed:').removesuffix(':fr')]
    for pid, codes in groups.items():
        sellers = {}
        for code in codes:
            row = items.get(f'pokemon:sealed:{code}:fr')
            if row is None:
                continue
            prices.setdefault(pid, None)
            for offer in row.get('offres') or []:
                if offer.get('stock_status') not in ('en_stock', 'stock_faible') or offer.get('abimee'):
                    continue
                vendor, price = offer.get('vendor_id'), offer.get('product')
                if not vendor or type(price) not in (float, int) or not 0 < price < float('inf'):
                    continue
                cents = round(Decimal(str(price)) * 100)
                if cents and (vendor not in sellers or cents < sellers[vendor]['price']):
                    sellers[vendor] = dict(shop=offer.get('vendor_name') or vendor, price=cents)
        if sellers:
            offers = sorted(sellers.values(), key=lambda o: o['price'])
            prices[pid] = dict(low=offers[0]['price'], median=median(o['price'] for o in offers),
                                    offers=offers)
    if not any(prices.values()):
        raise ValueError('No usable offers')
    return dict(date=stamp, prices=prices, sealed=sealed)


def read():
    try:
        return json.loads(CACHE.read_text())
    except (OSError, ValueError):
        return {}


def refresh():
    response = requests.get(URL, timeout=(5, 30))
    response.raise_for_status()
    snapshot = summarize(response.json())
    previous = read()
    if previous and datetime.fromisoformat(snapshot['date']) < datetime.fromisoformat(previous['date']):
        raise ValueError('Outdated catalogue')
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', dir=CACHE.parent, delete=False) as tmp:
        json.dump(snapshot, tmp)
    Path(tmp.name).replace(CACHE)
    return snapshot


def annotate(lots, snapshot):
    prices = snapshot.get('prices', {})
    sealed = {(p['name'].casefold(), p['setid'], p['kind'].casefold()): (sku, p)
              for sku, p in snapshot.get('sealed', {}).items()}
    for lot in lots:
        if (lot['lang'] or '').upper() == 'FR':
            key = lot['name'].strip().casefold(), lot['setid'], (lot['kind'] or '').casefold()
            pid = PRODUCTS.get(key)
            # Use Miraidon as the valuation reference for Koraidon.
            sku, product = sealed.get(key, (None, {}))
            if product.get('image') and not lot.get('photo'):
                lot['photo'] = {'src': product['image'], 'source': 'PokéGator'}
            source = str(72 if pid == 63 else pid) if pid else sku
            if source not in prices:
                continue
            market = prices[source]
            if market and (pid in TEN_PACKS or pid == 134):
                count = 6 if pid == 134 else 10
                unit = 'coffret' if pid == 134 else ('ETB' if MATCHES[pid][1] == 'Case' else 'bundle')
                market = dict(market, low=count * market['low'], median=count * market['median'],
                              estimate=f'{count} × {unit}', multiplier=count)
            elif market and pid in (63, 78):
                market = dict(market, estimate='Miraidon ETB' if pid == 63 else 'Tomberro')
            lot['market'] = market
