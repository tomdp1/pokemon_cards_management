"""Record documentation issues without changing the source or booking unknown sales."""
import json
from fetch import DATA
from seed import records,iso
from workbook import amount

def audit(db):
    raw=json.loads((DATA/'google.json').read_text())
    purchases={r['Produit_achat_id']:r for r in records(raw['Achats'])}
    sales=records(raw['Ventes'])
    with db:
        for s in sales:
            ref=str(s['Produit_vente_id'])
            key=s['Produit_achat_id']
            p=purchases.get(key)
            if not p:
                if not db.execute('SELECT 1 FROM sales WHERE ref=?',(ref,)).fetchone():
                    db.execute('INSERT OR IGNORE INTO pending VALUES (?,?,?,?,?)',
                               (ref,str(key),iso(s['Dates']),s['Plateforme'],amount(str(s['Prix de vente']))))
                continue
            if p['Type']!='Cartes':
                continue
            reasons=[]
            if not s.get('Produit Achat'):
                reasons.append('Product name missing in Ventes. Confirm the purchase link.')
            if s.get('Produit Achat') and s['Produit Achat'].strip()!=p['Produit'].strip():
                reasons.append('Product names disagree.')
            if not p.get('Scellé'):
                reasons.append('Achats marks this item as unsealed. Check whether to include it.')
            count=sum(row['Produit_achat_id']==key for row in sales)
            if count>p['Quantitée']:
                reasons.append('More sales than units purchased. Check the duplicate link.')
            elif count<p['Quantitée'] and p.get('Status'):
                reasons.append(f"Achats status {p['Status']} · {count} of {p['Quantitée']} units linked. Check remaining stock.")
            if reasons:
                db.execute('INSERT OR IGNORE INTO notes VALUES(?, ?, 0)',(ref,' '.join(reasons)))

if __name__=='__main__':
    from main import connect,app
    audit(connect(app.config['DATABASE']))
