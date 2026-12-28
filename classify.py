"""Backfill previously unclassified products in the local French catalogue."""
import json
from fetch import DATA
from main import app, connect
from seed import SETS

def backfill(db):
    products = json.loads((DATA/'google.json').read_text())['Produit List']
    names = {row[1]:row[0].strip() for row in products[1:] if len(row)>1}
    valid = {s['id'] for s in json.loads((DATA/'index.json').read_text())}
    with db:
        for key in (52,56,57,58,65,66,81,82,84,88,99,120,134,144):
            series = SETS[key]
            if series not in valid:
                raise ValueError(series)
            for table in ('lots','products'):
                db.execute(f"UPDATE {table} SET setid=? WHERE name=? AND coalesce(setid,'')=''",
                           (series,names[key]))

if __name__=='__main__':
    backfill(connect(app.config['DATABASE']))
