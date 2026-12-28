"""Preview and import the three source tabs as a single transaction."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from io import BytesIO
import re
import unicodedata

from openpyxl import load_workbook

TABS = ['Produit List', 'Achats', 'Ventes']
PRODUCT = {
    'product': ('Product key', 'id produit|ref produit|code produit|cle produit|sku|product id|id'),
    'name': ('Name', 'nom produit|nom du produit|produit|nom|product|designation|description'),
    'kind': ('Type', 'type|type produit|format|categorie'),
    'lang': ('Language', 'langue|language|lang'),
    'setid': ('Set name or ID', 'extension|serie|set|set id'),
}
COMMON = {
    'ref': ('Purchase key *','id achat|achat id|cle achat|ref achat|numero achat|purchase id|id transaction'),
    'day': ('Date *','date|date achat|date vente|date d achat|date de vente'),
    'qty': ('Quantity (default 1)','quantite|qte|qty|nombre|quantite vendue|quantite achetee'),
    'source': ('Source','vendeur|acheteur|plateforme|site|magasin|boutique|source|fournisseur'),
}
FIELDS = [PRODUCT, {**COMMON,**PRODUCT,'cost':('Paid *','prix achat total|prix total|total achat|montant|total|prix achat|prix d achat|prix')},
          {**COMMON,'gross':('Revenue *','prix vente total|prix total|total vente|montant|total|prix vente|prix de vente|prix'),
           'fees':('Total fees','frais|commission|frais de vente|frais totaux')}]

def zero_purchase_key(key):
    return bool(re.fullmatch(r'0+(?:[.,]0+)?', str(key).strip()))

def norm(value):
    return re.sub('[^a-z0-9]+',' ',unicodedata.normalize('NFKD',value.lower()).encode('ascii','ignore').decode()).strip()

def clean(v):
    if isinstance(v, date):
        return v.strftime('%Y-%m-%d')
    return '' if v is None else str(v).strip()

def read(raw, options):
    book=load_workbook(BytesIO(raw),read_only=True,data_only=True)
    tabs=[]
    for i,title in enumerate(TABS):
        sheet=next((s for s in book if norm(s.title)==norm(title)),None)
        if sheet is None:
            raise ValueError('Missing tab '+title)
        rows=[(n,list(map(clean,row))) for n,row in enumerate(sheet.values,1) if any(map(clean,row))]
        if not rows:
            raise ValueError('Empty tab '+title)
        n=int(options.get(f'header{i}',rows[0][0]))
        headers=dict(rows).get(n)
        if not headers:
            raise ValueError('Choose a populated header row for '+title)
        mapping={}
        for key,(label,aliases) in FIELDS[i].items():
            default=next((str(j) for alias in aliases.split('|') for j,h in enumerate(headers)
                          if norm(h)==alias),'')
            mapping[key]=options.get(f'{i}_{key}',default)
        tabs.append(dict(title=title,headers=headers,n=n,mapping=mapping,fields=FIELDS[i],
                         rows=[(r,row) for r,row in rows if r>n]))
    book.close()
    return tabs

def amount(value):
    s=re.sub(r'[€\s]','',value)
    if ',' in s:
        s=s.replace('.','').replace(',','.')
    try:
        value=Decimal(s)
        if not value.is_finite() or value<0 or value>10**9:
            raise ValueError
        return int((value*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    except (InvalidOperation, ValueError):
        raise ValueError('Missing or invalid amount')

def day(value):
    for fmt in ('%Y-%m-%d','%d/%m/%Y','%d-%m-%Y','%d/%m/%y'):
        try:
            return datetime.strptime(value,fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError('Missing or invalid date')

def prepare(tabs,options,sets):
    refs={}
    for s in sets:
        for label in (s['id'],s['name'],s.get('code')):
            if label:
                refs.setdefault(label.casefold(),set()).add(s['id'])
    products, lots, sales, errors = {}, {}, [], []
    for i,tab in enumerate(tabs):
        for n,row in tab['rows']:
            if f'skip{i}_{n}' in options:
                continue
            v={k:row[int(j)] if j else '' for k,j in tab['mapping'].items()}
            if not any(v.values()) or zero_purchase_key(v.get('ref')):
                continue
            try:
                if i<2:
                    key=v['product']
                    product={k:v[k] or products.get(key,{}).get(k,'') for k in PRODUCT if k!='product'}
                    product['name']=product['name'] or key
                    if not product['name']:
                        raise ValueError('Map a product name or key')
                    matches=refs.get(product['setid'].casefold(),set())
                    product['setid']=next(iter(matches)) if len(matches)==1 else ''
                    if i==0:
                        key=key or product['name']
                        if key in products:
                            raise ValueError('Duplicate product key '+key)
                        products[key]=product
                        continue
                ref=v['ref']
                if not ref:
                    raise ValueError('Missing purchase key')
                qty=int(v['qty'] or '1')
                if not 0<qty<=1000000:
                    raise ValueError('Invalid quantity')
                record=dict(day=day(v['day']),qty=qty,source=v['source'])
                factor=qty if f'unit{i}' in options else 1
                if i==1:
                    if ref in lots:
                        raise ValueError('Duplicate purchase key '+ref)
                    lots[ref]=dict(record,**product,ref=ref,cost=amount(v['cost'])*factor)
                else:
                    if ref not in lots:
                        raise ValueError('Unmatched purchase '+ref)
                    if record['day']<lots[ref]['day']:
                        raise ValueError('Sale before purchase '+ref)
                    if qty+sum(s['qty'] for s in sales if s['link']==ref)>lots[ref]['qty']:
                        raise ValueError('Sales exceed quantity for '+ref)
                    sales.append(dict(record,link=ref,ref='Ventes:'+str(n),gross=amount(v['gross'])*factor,
                                      fees=amount(v['fees'] or '0')))
            except (ValueError,IndexError) as exc:
                errors.append(f"{tab['title']} row {n} · {exc}")
    if not lots:
        errors.append('No purchases matched. Check the mappings.')
    return list(products.values()),list(lots.values()),sales,errors

def commit(db,products,lots,sales):
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM lots WHERE ref IS NOT NULL').fetchone():
            raise ValueError('A workbook has already been imported.')
        db.executemany('INSERT INTO products VALUES (:name,:kind,:lang,:setid)',products)
        db.executemany('INSERT INTO lots(ref,name,kind,lang,setid,day,source,qty,cost) VALUES '
                       '(:ref,:name,:kind,:lang,:setid,:day,:source,:qty,:cost)',lots)
        db.executemany('INSERT INTO sales(ref,lot,day,source,qty,gross,fees) VALUES '
                       '(:ref,(SELECT id FROM lots WHERE ref=:link),:day,:source,:qty,:gross,:fees)',sales)
