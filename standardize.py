"""Apply the curated product names to rows from the original sheet."""
from pathlib import Path
import json
import sqlite3
from uuid import uuid4

from fetch import DATA
from main import app, connect, ledger
from photos import photo_key
from product_names import NAMES
from seed import SETS


def migrate(db):
    rows=json.loads((DATA/'google.json').read_text())['Produit List'][1:]
    mapping={row[0].strip():row[1] for row in rows if len(row)>1 and row[1] in NAMES}
    with db:
        db.execute('BEGIN IMMEDIATE')
        before=ledger(db)
        for table in ('lots','products'):
            for record in db.execute(f'SELECT rowid AS pk,* FROM {table}').fetchall():
                old=dict(record)
                pid=mapping.get(old['name'])
                if not pid:
                    continue
                current=dict(old,name=NAMES[pid])
                if pid in (12,46,52,159,162):
                    current.update(kind={12:'ETB',46:'Display',52:'Duopack',159:'Tripack',162:'Ultra Premium Collection'}[pid],setid=SETS[pid])
                db.execute(f'UPDATE {table} SET name=:name,kind=:kind,setid=:setid WHERE rowid=:pk',current)
                if photo_key(old)!=photo_key(current):
                    db.execute('UPDATE photos SET key=? WHERE key=?',(photo_key(current),photo_key(old)))
        db.execute('''DELETE FROM products WHERE rowid NOT IN
                      (SELECT min(rowid) FROM products GROUP BY name,kind,lang,setid)''')
        after=ledger(db)
        assert before['sales']==after['sales']
        assert len(before['lots'])==len(after['lots'])
        for old,new in zip(before['lots'],after['lots']):
            assert all(new[k]==v for k,v in old.items() if k not in ('name','kind','setid'))


if __name__=='__main__':
    db=connect(app.config['DATABASE'])
    with sqlite3.connect(DATA/f'before-names-{uuid4().hex}.sqlite') as backup:
        db.backup(backup)
    migrate(db)
