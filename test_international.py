from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import international as intl
import pokegator as pg


class ReferenceTests(TestCase):
    def test_tracker_metadata_and_cache(self):
        with TemporaryDirectory() as tmp, mock.patch.object(intl, 'CACHE', Path(tmp)), \
                mock.patch.object(intl, 'settings', return_value=[('pokemonpricetracker_api_key', 'test')]), \
                mock.patch.object(intl, 'set_index', return_value={'jp/SV5K': 'jp/SV5K'}), \
                mock.patch.object(intl.requests, 'get') as request:
            request.return_value.json.return_value = {'data': [
                dict(name='Wild Force Booster Pack', setName='SV5K: Wild Force',
                     tcgPlayerId='565224', unopenedPrice=100),
                dict(name='Code Card - Wild Force Booster Pack', tcgPlayerId='123'),
            ]}
            rows = intl.search('Wild Force', 'JP')
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]['setid'], 'jp/SV5K')
            self.assertNotIn('unopenedPrice', rows[0])
            self.assertEqual(intl.search('wild force', 'JP'), rows)
            request.assert_called_once()
            self.assertEqual(request.call_args.kwargs['params']['limit'], 5)

    def test_french_catalogue_includes_unpriced_and_new_products(self):
        rows = {}
        for code, line in [('sv03-5', 'sv03.5'), ('me05', 'me05'), ('hors-extension', None)]:
            sku = f'pokemon:sealed:{code}:bundle:fr'
            rows[sku] = dict(item=dict(name=code+' bundle', line_code=line, product_type='bundle'))
        products = dict(pg.sealed_products(rows))
        self.assertEqual([p['setid'] for p in products.values()], ['sv3pt5', 'me5', ''])
        lot = list(products.values())[0].copy()
        pg.annotate([lot], dict(sealed=products, prices={next(iter(products)): {'low': 4500}}))
        self.assertEqual(lot['market']['low'], 4500)
