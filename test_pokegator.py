from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import pokegator as pg
from main import app, connect


def row(code, offers):
    return {'item': {'item_id': f'pokemon:sealed:{code}:fr', 'language': 'fr'}, 'offres': offers}


def offer(shop, price, status='en_stock', damaged=False):
    return dict(vendor_id=shop, product=price, stock_status=status, abimee=damaged)


class MarketTest(TestCase):
    def setUp(self):
        self.catalog = dict(genere_a='2026-12-29T19:14:59+00:00', total=4,
                            filters=dict(zone='FR_METRO', include_stale=False), data=[
            row('sv02:etb', [offer('a', 90), offer('b', 120.01), offer('c', 1, 'precommande'),
                             offer('d', 10, damaged=True), offer('e', -10), offer('f', None)]),
            row('sv02:etb:starters', [offer('a', 80, 'stock_faible')]),
            row('sv01:etb:koraidon', [offer('a', 140)]),
            row('sv01:etb:miraidon', []),
        ])

    def test_unique_shops_and_variants(self):
        snapshot = pg.summarize(self.catalog)
        prices = snapshot['prices']
        self.assertEqual(prices['73']['low'], 8000)
        self.assertEqual(prices['73']['median'], 10000.5)
        self.assertEqual(len(prices['73']['offers']), 2)
        self.assertEqual(prices['63']['median'], 14000)
        self.assertIsNone(prices['72'])
        lots = [dict(name=pg.NAMES[73], setid='sv2', lang=lang, kind=kind)
                for lang, kind in [('FR', 'ETB'), ('EN', 'ETB'), ('JP', 'ETB'), ('FR', 'Case')]]
        pg.annotate(lots, snapshot)
        self.assertEqual(['market' in lot for lot in lots], [True, False, False, False])

    def test_miraidon_includes_dateacard_vault(self):
        rows = self.catalog['data']
        rows[-1] = row('sv01:etb:miraidon', [offer('cmay-collections.com', 362.99)])
        rows.append(row('sv01:etb:miraidon-vault', [offer('dateacard.fr', 149.90)]))
        self.catalog['total'] = len(rows)
        prices = pg.summarize(self.catalog)['prices']
        self.assertEqual(prices['72']['low'], 14990)
        self.assertEqual(prices['72']['median'], 25644.5)
        self.assertEqual(prices['63']['low'], 14000)

    def test_vault_offers_match_only_the_correct_etb(self):
        self.catalog['data'] = [
            row('sv02:etb', [offer('sneyzen', 179.99, damaged=True)]),
            row('sv02:etb:vault', [offer('dateacard', 184.90)]),
            row('sv03:etb:vault', [offer('dateacard', 189.90)]),
            row('sv01:etb:vault', [offer('unknown artwork', 99)]),
        ]
        prices = pg.summarize(self.catalog)['prices']
        self.assertEqual(prices['73']['low'], 18490)
        self.assertEqual(prices['75']['low'], 18990)
        self.assertNotIn('72', prices)
        self.assertNotIn('63', prices)

    def test_stock_estimates(self):
        lots = [dict(name=pg.NAMES[i], setid=pg.MATCHES[i][0], kind=pg.MATCHES[i][1], lang='FR')
                for i in [63, 72, 101, 109, 121, 122, 130, 133, 134]]
        rows = self.catalog['data']
        rows[-1] = row('sv01:etb:miraidon', [offer('a', 149.9)])
        for _, _, codes in pg.TEN_PACKS.values():
            rows.append(row(codes.split()[0], [offer('a', 30), offer('b', 35.01)]))
        self.catalog['total'] = len(rows)
        pg.annotate(lots, pg.summarize(self.catalog))
        self.assertEqual(lots[0]['market']['low'], 14990)
        self.assertEqual(lots[0]['market']['offers'], lots[1]['market']['offers'])
        self.assertNotIn('estimate', lots[1]['market'])
        for lot in lots[2:-1]:
            self.assertEqual(lot['market']['low'], 30000)
            self.assertEqual(lot['market']['median'], 32505)
            self.assertEqual(lot['market']['offers'][0]['price'], 3000)
        self.assertNotIn('market', lots[-1])

    def test_first_partners_and_evoli(self):
        self.catalog['data'] = [
            row('me05-5-pp:coffret:1-serie', [offer('a', 49.99), offer('b', 59.9)]),
            row('me05-5-pp:coffret:2-serie', [offer('a', 15)]),
            row('sv03:tripack:tombero', [offer('a', 30)]),
            row('sv03:tripack:tomberro', [offer('b', 40)]),
        ]
        lots = [dict(name=pg.NAMES[i], setid=pg.MATCHES[i][0], kind=pg.MATCHES[i][1], lang='FR')
                for i in (134, 78)]
        pg.annotate(lots, pg.summarize(self.catalog))
        case, tripack = [lot['market'] for lot in lots]
        self.assertEqual((case['low'], case['median'], case['multiplier']), (29994, 32967, 6))
        self.assertEqual((tripack['low'], tripack['median'], tripack['estimate']), (3000, 3500, 'Tomberro'))

    def test_poster_tripacks_are_separate_from_stickers(self):
        self.catalog['data'] = [
            row('sv08-5:tripack', [offer('a', 34.99)]),
            row('sv08-5:tripack:autocollant-givrali', [offer('b', 15)]),
            row('me05-5:tripack', [offer('a', 37.49)]),
            row('me05-5:tripack:lucario', [offer('b', 19)]),
        ]
        lots = [dict(name=pg.NAMES[pid], kind='Tripack', lang='FR', setid=series)
                for pid, series in [(107, 'sv8pt5'), (159, 'me55')]]
        pg.annotate(lots, pg.summarize(self.catalog))
        self.assertEqual([lot['market']['low'] for lot in lots], [3499, 3749])

    def test_keep_previous_snapshot(self):
        with TemporaryDirectory() as folder, mock.patch.object(pg, 'CACHE', Path(folder)/'prices.json'), \
                mock.patch.object(pg.requests, 'get') as fetch:
            fetch.return_value.json.return_value = self.catalog
            saved = pg.refresh()
            self.catalog['total'] += 1
            with self.assertRaises(ValueError):
                pg.refresh()
            self.assertEqual(pg.read(), saved)

    def test_catalogue_uses_purchase_language(self):
        with TemporaryDirectory() as folder, mock.patch.dict(app.config, DATABASE=folder+'/db.sqlite'):
            db = connect(app.config['DATABASE'])
            with db:
                db.execute("INSERT INTO products VALUES (?, 'Booster', 'JP', 'sm75')", (pg.NAMES[143],))
                db.execute("INSERT INTO lots(name,kind,lang,setid,qty,cost) VALUES (?, 'Booster', 'EN', 'sm75', 1, 100)", (pg.NAMES[143],))
            db.close()
            state = app.test_client().get('/api').get_json()
            self.assertEqual([r['lang'] for r in state['lots'] + state['products']], ['EN'])
