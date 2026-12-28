"""Cache Cardex logos for the sets in the local catalogue."""
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

from main import app, connect

def cache_logo(item):
    url = item.get('logo')
    if not url or not url.startswith('https://cdn.cardex-api.dev/'):
        return
    dest = Path('static/set-logos')/(item['id'].replace('/', '-')+'.webp')
    if dest.exists():
        return
    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        with Image.open(BytesIO(response.content)) as logo:
            logo.thumbnail((300, 150))
            logo.convert('RGBA').save(dest, 'WEBP', quality=92)
    except (OSError, requests.RequestException) as error:
        print(item['id'],error)

if __name__=='__main__':
    Path('static/set-logos').mkdir(exist_ok=True)
    db = connect(app.config['DATABASE'])
    used = {r[0] for r in db.execute('SELECT setid FROM lots UNION SELECT setid FROM products')}
    sets = json.loads(Path('data/index.json').read_text())
    with ThreadPoolExecutor(4) as workers:
        list(workers.map(cache_logo, [s for s in sets if s['id'] in used]))
