"""Product references and optional catalogue-local photo overrides."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import time

from PIL import Image, ImageOps

REFERENCES = json.loads(Path(__file__).with_name('product_photos.json').read_text())
CACHE = Path(__file__).parent / 'static' / 'product-images'


def photo_key(product):
    fields = [str(product.get(k) or '').strip().casefold() for k in ('name', 'lang', 'setid')]
    return sha256(json.dumps(fields).encode()).hexdigest()


def annotate(rows, overrides):
    for row in rows:
        key = photo_key(row)
        row['photoKey'] = key
        if key in overrides:
            row['photo'] = {'src': f'/photos/{key}?v={overrides[key]}', 'custom': True}
            continue
        ref = REFERENCES.get(row['name'])
        if not ref or ref['setid'] != row['setid']:
            continue
        pid = ref['id']
        src = (f'/static/product-images/{pid}.webp' if (CACHE/f'{pid}.webp').exists()
               else f'https://product-images.tcgplayer.com/fit-in/437x437/{pid}.jpg')
        row['photo'] = dict(ref, src=src)


def resize(stream, size=1100):
    with Image.open(stream, formats=['JPEG', 'PNG', 'WEBP']) as image:
        if image.width * image.height > 32_000_000:
            raise ValueError('Photo is too large')
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
        result = ImageOps.exif_transpose(image).convert('RGBA')
        result.info.clear()
        output = BytesIO()
        result.save(output, format='WEBP', quality=88)
        return output.getvalue()


def cache():
    import requests
    CACHE.mkdir(parents=True, exist_ok=True)
    for pid in sorted({ref['id'] for ref in REFERENCES.values()}):
        target = CACHE/f'{pid}.webp'
        if target.exists():
            continue
        original = Path('data/photos')/f'{pid}.jpg'
        if original.exists():
            raw = original.read_bytes()
        else:
            time.sleep(.25)
            response = requests.get(f'https://product-images.tcgplayer.com/fit-in/437x437/{pid}.jpg',timeout=20)
            response.raise_for_status()
            raw = response.content
        target.write_bytes(resize(BytesIO(raw)))


if __name__ == '__main__':
    cache()
