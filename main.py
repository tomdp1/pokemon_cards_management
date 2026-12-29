from datetime import date
from pathlib import Path
import json
import sqlite3

from flask import redirect, abort
import hashlib, re
from fetch import settings
import workbook
import photos
import pokegator
import international
import requests
from PIL import Image
from flask import Response
from flask import Flask, g, jsonify, render_template, request

app = Flask(__name__)
app.config.update(MAX_CONTENT_LENGTH=25_000_000,MAX_FORM_PARTS=20000,DATABASE='data/catalog.sqlite', TRUSTED_HOSTS=['127.0.0.1','localhost'])
SCHEMA = """
CREATE TABLE IF NOT EXISTS photos(key TEXT PRIMARY KEY, version TEXT NOT NULL, image BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS notes(ref TEXT PRIMARY KEY, reason TEXT, reviewed INTEGER);
CREATE TABLE IF NOT EXISTS pending(ref TEXT PRIMARY KEY, original TEXT, day TEXT, source TEXT, gross INTEGER);
CREATE TABLE IF NOT EXISTS products(name TEXT,kind TEXT,lang TEXT,setid TEXT);
CREATE TABLE IF NOT EXISTS lots(
 id INTEGER PRIMARY KEY, ref TEXT UNIQUE, name TEXT NOT NULL, kind TEXT, lang TEXT,
 setid TEXT, day TEXT, source TEXT, qty INTEGER CHECK(qty>0), cost INTEGER CHECK(cost>=0), held INTEGER DEFAULT 0, supplier TEXT
);
CREATE TABLE IF NOT EXISTS sales(
 id INTEGER PRIMARY KEY, ref TEXT UNIQUE, lot INTEGER REFERENCES lots(id),
 day TEXT, source TEXT, qty INTEGER CHECK(qty>0), gross INTEGER CHECK(gross>=0),
 fees INTEGER CHECK(fees>=0)
);
"""

def connect(path):
    Path(path).parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.executescript(SCHEMA)
    if 'supplier' not in {r['name'] for r in db.execute('PRAGMA table_info(lots)')}:
        db.execute('ALTER TABLE lots ADD COLUMN supplier TEXT')
    return db

def database():
    if 'db' not in g:
        g.db = connect(app.config['DATABASE'])
    return g.db

@app.teardown_appcontext
def close(error):
    if 'db' in g:
        g.db.close()

def ledger(db):
    lots = {row['id']:dict(row, left=row['qty'], remaining=row['cost'])
            for row in db.execute('SELECT * FROM lots ORDER BY day DESC,id DESC')}
    sales = []
    for row in db.execute('SELECT * FROM sales ORDER BY day,id'):
        lot = lots[row['lot']]
        lot['left'] -= row['qty']
        if lot['left'] < 0:
            raise ValueError('Quantity exceeds available stock.')
        remaining = (lot['cost'] * lot['left'] + lot['qty']//2)//lot['qty']
        cost = lot['remaining'] - remaining
        lot['remaining'] = remaining
        sales.append(dict(row, cost=cost,profit=row['gross']-row['fees']-cost))
    return dict(lots=list(lots.values()),sales=sales[::-1])

@app.get('/')
def home():
    return render_template('index.html')

@app.get('/api')
def state():
    path = Path('data/index.json')
    data=ledger(database())
    notes={row['ref']:row['reason'] for row in database().execute('SELECT * FROM notes WHERE reviewed=0')}
    for sale in data['sales']:
        reasons=[notes.get(sale['ref'],'')]
        if not sale['source'] or sale['source']=='/':
            reasons.append('Missing platform or buyer.')
        if not sale['gross']:
            reasons.append('No sale price recorded.')
        if not sale['cost']:
            reasons.append('No purchase cost recorded.')
        sale['warning']=' '.join(reasons).strip()
        sale['note']=sale['ref'] in notes
    db = database()
    # The client builds the catalogue from purchases, including sold-out lots.
    # Only supplement it with products without a corresponding purchase.
    products = [dict(p) for p in db.execute('''
        SELECT * FROM products p WHERE NOT EXISTS (
            SELECT 1 FROM lots l WHERE l.held=0 AND trim(l.name)=trim(p.name) COLLATE NOCASE
            AND l.kind IS p.kind AND l.setid IS p.setid
        )''')]
    market = pokegator.read()
    photos.annotate(data['lots'] + products, dict(db.execute('SELECT key,version FROM photos')))
    pokegator.annotate(data['lots'], market)
    international.annotate(data['lots'])
    sets=json.loads(path.read_text()) if path.exists() else []
    french=json.loads(Path('series_fr.json').read_text())
    for series in sets:
        if series['id'] in french:
            series['fr']=french[series['id']]
            local=Path('static/set-logos')/('fr-'+series['id']+'.webp')
            if local.is_file():
                series['frLogo']='/'+local.as_posix()
        logo=Path('static/set-logos')/(series['id'].replace('/', '-')+'.webp')
        if logo.is_file():
            series['logo']='/'+logo.as_posix()
    return jsonify(**data, pending=[dict(x) for x in db.execute('SELECT * FROM pending')],
                   products=products, sets=sets, marketDate=market.get('date'))


@app.get('/api/sealed')
def sealed_catalogue():
    return jsonify(list(pokegator.read().get('sealed', {}).values()) + international.products())


@app.post('/api/sealed/search')
def search_sealed():
    data = request.get_json()
    if not isinstance(data, dict):
        abort(400)
    query = str(data.get('query', '')).strip()
    lang = data.get('lang')
    if lang not in ('EN', 'JP') or not 3 <= len(query) <= 100:
        abort(400)
    try:
        return jsonify(international.search(query, lang))
    except (OSError, ValueError, KeyError, TypeError, requests.RequestException):
        return 'Price Tracker unavailable. Check the API key or daily allowance.', 502


@app.post('/api/market/refresh')
def refresh_market():
    try:
        pokegator.refresh()
    except (requests.RequestException, OSError, KeyError, TypeError, ValueError, AttributeError):
        app.logger.exception('PokéGator refresh failed')
        return 'Unable to refresh offers. Previous prices retained.', 502
    return '', 204


@app.route('/photos/<key>', methods=['GET', 'POST', 'DELETE'])
def product_photo(key):
    db = database()
    if request.method in ('GET', 'HEAD'):
        row = db.execute('SELECT image FROM photos WHERE key=?', (key,)).fetchone()
        if not row:
            abort(404)
        return Response(row['image'], mimetype='image/webp', headers={'Cache-Control':'private, no-cache'})
    if request.headers.get('Sec-Fetch-Site') != 'same-origin':
        abort(403)
    rows = db.execute('SELECT name,lang,setid FROM lots UNION SELECT name,lang,setid FROM products')
    if not any(photos.photo_key(dict(row)) == key for row in rows):
        abort(404)
    if request.method == 'DELETE':
        with db:
            db.execute('DELETE FROM photos WHERE key=?', (key,))
        return '',204
    upload = request.files.get('image')
    if not upload:
        return 'Select a photo.',400
    try:
        image = photos.resize(upload.stream)
    except (OSError, ValueError, Image.DecompressionBombError):
        return 'Choose a JPEG, PNG or WebP photo up to 32 megapixels.',400
    with db:
        db.execute('INSERT OR REPLACE INTO photos VALUES (?,?,?)',
                   (key,hashlib.sha256(image).hexdigest()[:16],image))
    return '',204


@app.post('/api/review/<int:ref>')
def review(ref):
    if not request.is_json:
        abort(400)
    with database() as db:
        db.execute('UPDATE notes SET reviewed=1 WHERE ref=?',(str(ref),))
    return '',204

@app.post('/api/pending/<int:ref>/exclude')
def exclude(ref):
    if not request.is_json:
        abort(400)
    with database() as db:
        db.execute('DELETE FROM pending WHERE ref=?',(str(ref),))
    return '',204

@app.post('/api/<table>')
def save(table):
    if table not in ('lots','sales') or not request.is_json:
        return 'Invalid request',400
    obj = request.json
    db = database()
    def number(key, minimum=0):
        value = obj.get(key)
        if type(value) != int or not minimum <= value <= 10**11:
            raise ValueError('Check '+key)
        return value
    def string(key):
        return str(obj.get(key,'')).strip()[:250]
    try:
        with db:
            db.execute('BEGIN IMMEDIATE')
            fields = dict(day=date.fromisoformat(string('day')).isoformat(),
                          source=string('source'),qty=number('qty',1))
            if table == 'lots':
                fields.update(name=string('name'),kind=string('kind'),lang=string('lang'),
                              setid=string('setid'),cost=number('cost'))
                if 'supplier' in obj:
                    fields['supplier']=string('supplier')
                if 'held' in obj:
                    fields['held']=int(bool(obj['held']))
                if not fields['name']:
                    raise ValueError('Enter a product name.')
            else:
                lot = number('lot',1)
                parent = db.execute('SELECT day FROM lots WHERE id=?',(lot,)).fetchone()
                if not parent or fields['day'] < parent['day']:
                    raise ValueError('Select a purchase on or before the sale date.')
                fields.update(lot=lot,gross=number('gross'),fees=number('fees'))
                if obj.get('pending') and not obj.get('id'):
                    pending=db.execute('SELECT * FROM pending WHERE ref=?',(string('pending'),)).fetchone()
                    if not pending:
                        raise ValueError('Already resolved')
                    fields.update(ref=pending['ref'])
                    db.execute('DELETE FROM pending WHERE ref=?',(pending['ref'],))
                    db.execute('UPDATE lots SET held=0 WHERE id=?',(lot,))
            if obj.get('id'):
                rowid = number('id',1)
                if table=='lots' and db.execute('SELECT 1 FROM sales WHERE lot=? AND day<?',
                                                 (rowid,fields['day'])).fetchone():
                    raise ValueError('A sale predates this purchase.')
                assignments = ','.join(k+'=?' for k in fields)
                if not db.execute(f'UPDATE {table} SET {assignments} WHERE id=?',
                                  [*fields.values(),rowid]).rowcount:
                    raise ValueError('Record no longer exists.')
            else:
                columns = ','.join(fields)
                placeholders = ','.join('?' for _ in fields)
                db.execute(f'INSERT INTO {table} ({columns}) VALUES ({placeholders})',list(fields.values()))
            ledger(db)
    except ValueError as exc:
        return str(exc),400
    return '',204

@app.post('/api/sales/<int:rowid>/undo')
def undo(rowid):
    if not request.is_json:
        return '',400
    with database() as db:
        db.execute('DELETE FROM sales WHERE id=?',(rowid,))
    return '',204

@app.route('/import',methods=['GET','POST'])
def importer():
    path=Path(app.config.get('WORKBOOK','data/sheet.xlsx'))
    sheet=next((v for k,v in settings() if k=='google_api_url' and re.fullmatch('[a-zA-Z0-9_-]{20,}',v)),None) if Path('.env').exists() else None
    context=dict(sheet=sheet,errors=[])
    if database().execute('SELECT 1 FROM lots WHERE ref IS NOT NULL').fetchone():
        return render_template('import.html',done=True)
    if request.method=='POST' and request.headers.get('Sec-Fetch-Site')!='same-origin':
        abort(403)
    upload=request.files.get('file')
    try:
        if upload or path.exists():
            raw=upload.read() if upload else path.read_bytes()
            digest=hashlib.sha256(raw).hexdigest()
            if not upload and request.method=='POST' and request.form.get('digest')!=digest:
                raise ValueError('The workbook changed. Reload this page.')
            tabs=workbook.read(raw,request.form)
            if upload:
                path.write_bytes(raw)
            context.update(tabs=tabs,digest=digest)
            if request.form.get('action') in ('preview','commit'):
                index=Path('data/index.json')
                products,lots,sales,errors=workbook.prepare(tabs,request.form,json.loads(index.read_text()) if index.exists() else [])
                context.update(products=products,lots=lots,sales=sales,errors=errors)
                if not errors and request.form['action']=='commit':
                    workbook.commit(database(),products,lots,sales)
                    return redirect('/')
    except ValueError as error:
        context['errors']=[str(error)]
    except Exception:
        app.logger.exception('Workbook read failed')
        context['errors']=['Unable to import. Check the Excel file and column selections.']
    return render_template('import.html',**context)

if __name__ == '__main__':
    app.run(port=5055)
