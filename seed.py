"""One-time import for the owner's French Google Sheets format."""
import json
from collections import defaultdict
from decimal import Decimal
from openpyxl.utils.datetime import from_excel
from fetch import DATA
from product_names import NAMES
from main import connect, ledger, app
from workbook import amount, norm, zero_purchase_key

# Produit ID is stable even when the localized display name changes.
GROUPS = {
    # Mixed products follow the featured card's expansion or anniversary family.
    'swsh7':[46], 'swsh10':[52,56,57,58],
    'cel25':[12,13,14], 'swsh11':[53], 'swsh12':[61], 'swsh12pt5':[54,55,67,68,69],
    'pgo':[59,60,62,70], 'sv1':[63,64,65,66,71,72,81], 'sv2':[73,74], 'sv3':[75,76,77,78,82],
    'sv3pt5':[79,80,83], 'sv4':[84,88,89,90,91], 'sv4pt5':[85,86,87,92],
    'sv5':[93,94,98], 'sv6':[95,96,99], 'sv6pt5':[97,100], 'sv7':[103,104,110],
    'sv8':[101,102,105], 'sv8pt5':[106,107,108,109,111,112,115,119],
    'sv9':[113,114,118,120], 'sv10':[116,117], 'rsv10pt5':[121,124], 'zsv10pt5':[122,123],
    'me1':[125,126,127], 'me2':[128,129,130,131], 'me2pt5':[132,133],
    'me3':[146], 'me4':[135,136,147,148], 'me5':[149], 'me55':[134,144,*range(150,163)],'me6':[163,164],
    'jp/S4':[137],'jp/SM12A':[138],'jp/SM10B':[139],'jp/SM11':[140],'jp/SM10':[141],
    'jp/M2':[142], 'sm75':[143], 'ex13':[145]
}
SETS={key:s for s,keys in GROUPS.items() for key in keys}

def kind(name):
    text = norm(name)
    if 'display' in text and 'bundle' in text:
        return 'Display Bundle'
    for token, label in (
        ('case', 'Case'), ('elite', 'ETB'), ('etb', 'ETB'),
        ('display', 'Display'), ('boite de', 'Display'),
        ('tripack', 'Tripack'), ('duopack', 'Duopack'), ('pack 2 boosters', 'Duopack'),
        ('blister', 'Blister'), ('pokebox', 'Pokebox'), ('bundle', 'Bundle'),
        ('ultra premium', 'Ultra Premium Collection'), ('upc', 'Ultra Premium Collection'),
        ('cahier', 'Collection Box'), ('booster', 'Booster'),
    ):
        if token in text:
            return label
    return 'Collection Box'

def records(rows):
    entries = (dict(zip(rows[0],row)) for row in rows[1:] if row and row[0]!='')
    return [entry for entry in entries if not zero_purchase_key(entry.get('Produit_achat_id'))]

def iso(value):
    return from_excel(value).date().isoformat()

def prices(sales):
    # Allocate fractional cents within a bundled sale while preserving its total.
    groups=defaultdict(list)
    for s in sales:
        groups[s['Vente_id']].append((s['Produit_vente_id'],Decimal(str(s['Prix de vente']))*100))
    result={}
    for group in groups.values():
        extra=round(sum(v for _,v in group))-sum(int(v) for _,v in group)
        for rank,(key,value) in enumerate(sorted(group,key=lambda t:t[1]%1,reverse=True)):
            result[key]=int(value)+(rank<extra)
    return result

def seed(db):
    raw=json.loads((DATA/'google.json').read_text())
    names={x['Produit ID']:x['Description'].strip() for x in records(raw['Produit List'])}
    kinds={pid:kind(name) for pid,name in names.items()}
    kinds.update({12:'ETB',52:'Duopack',159:'Tripack',162:'Ultra Premium Collection'})
    names.update(NAMES)
    lots={x['Produit_achat_id']:x for x in records(raw['Achats']) if x['Type']=='Cartes' and x['id_produit']!=45}
    sales=[x for x in records(raw['Ventes']) if x['Produit_achat_id'] in lots]
    totals=prices(sales)
    if not set(SETS.values()) <= {x['id'] for x in json.loads((DATA/'index.json').read_text())}:
        raise ValueError('Missing Cardex sets')
    with db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM lots').fetchone():
            raise ValueError('Only import into an empty database')
        languages=defaultdict(set)
        for ref,row in lots.items():
            pid=row['id_produit']
            name=names[pid]
            lang={'JAP':'JP'}.get(row['Langue'].upper(),row['Langue'].upper())
            languages[pid].add(lang)
            db.execute("""INSERT INTO lots(ref,name,kind,lang,setid,day,source,qty,cost,held,supplier)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       (str(ref),name,kinds[pid],lang,SETS.get(pid,''),iso(row['Date']),row['Plateforme'],
                        row['Quantitée'],amount(str(row['Prix'])),int(ref in (107,110)),row.get('Vendeur','')))
        for pid,langs in languages.items():
            for lang in langs:
                db.execute('INSERT INTO products VALUES(?,?,?,?)',
                               (names[pid],kinds[pid],lang,SETS.get(pid,'')))
        for pid in (89,105,108,135,136):
            db.execute('INSERT INTO products VALUES(?,?,?,?)',(names[pid],kinds[pid],'FR',SETS[pid]))
        db.execute('DELETE FROM products WHERE rowid NOT IN (SELECT min(rowid) FROM products GROUP BY name,kind,lang,setid)')
        for row in sales:
            key=row['Produit_vente_id']
            ref=row['Produit_achat_id']
            if key==110 and ref==108:
                db.execute('INSERT INTO pending VALUES(?,?,?,?,?)',
                           (str(key),str(ref),iso(row['Dates']),row['Plateforme'],totals[key]))
                continue
            lot=db.execute('SELECT * FROM lots WHERE ref=?',(str(ref),)).fetchone()
            if iso(row['Dates'])<lot['day'] or abs(lot['cost']/lot['qty']-100*row["Prix d'achat"])>0.51:
                raise ValueError(f'Check sale {key}')
            db.execute('INSERT INTO sales(ref,lot,day,source,qty,gross,fees) VALUES(?,?,?,?,1,?,0)',
                       (str(key),lot['id'],iso(row['Dates']),row['Plateforme'],totals[key]))
        state=ledger(db)
        print('Lots',len(state['lots']),'linked sets',sum(bool(l['setid']) for l in state['lots']))
        print('Sales',len(state['sales']),'Revenue and profit cents',*[sum(x[k] for x in state['sales']) for k in ('gross','profit')])
        print('Available units and cost cents',*[sum(x[k] for x in state['lots'] if not x['held']) for k in ('left','remaining')])

if __name__=='__main__':
    from review import audit
    db=connect(app.config['DATABASE'])
    seed(db)
    audit(db)
