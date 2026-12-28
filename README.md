# Sealed

Run `uv sync` and `uv run python main.py`, then visit http://127.0.0.1:5055. The app runs locally. Back up `data/catalog.sqlite` with the app stopped. Never commit the data directory, Google service account key or .env.

## Daily use

[Stock](http://127.0.0.1:5055/#stock) combines available units by product name, language, type and set. The average unit cost equals the total remaining cost of those lots divided by the number of available units. Held and sold units are excluded. Stock totals use the unrounded lot balances. Select a lot count to open that product’s purchase history, including sold-out lots.

[Purchases](http://127.0.0.1:5055/#purchases) shows each lot with its supplier, purchase date, total paid and remaining quantity. When selling from Stock, choose the actual lot if there are several. Record a separate sale line for each lot when a sale spans purchases.

The Cardex picker sorts sets by release date, newest first. Choosing a language narrows the list. A matching product or compatible selected set takes precedence over the latest release suggestion. The suggestion is editable and can be cleared. French uses localized sets, Japanese uses Japanese releases, and other languages use international releases except Korean, which shows all available sets because Cardex has no Korean index.

Add purchases directly or start from a product or Cardex set in Catalogue. Enter the total paid for the whole lot including purchase fees. Use Sell on the correct lot. Enter the total revenue and the fees and shipping you paid for that sale. Edit or undo sales from Sales & profit.

Priority review shows all dates. Match unresolved sales to a purchase or exclude unrelated entries. Verified clears a source warning after you check it. Edit a held purchase and clear its checkbox to release stock. Sale numbers refer to Produit_vente_id and purchase numbers to Produit_achat_id.

## Initial load

The existing database was seeded once. New entries are local. The scripts never write to Google. For an empty installation using the same source workbook and IDs:

1. Put the service account file at google_key.json, the spreadsheet ID in google_api_url and the Cardex key in cardex_api_key in .env.
2. Run `uv run python fetch.py` to cache Cardex sets and logo URLs. Logos load from Cardex when online.
3. Run `uv run python sheets.py` to read Achats, Ventes and Produit List. This updates only the private local snapshot.
4. Run `uv run python seed.py` once on an empty database. The seed includes mappings and exceptions specific to this sheet. Check them before using a different workbook. The manual Excel importer is a separate option for an empty installation and requires manual filtering.

Each matched Ventes row uses one unit. Prix is the purchase line total including allocated fees. The app spreads cents across units and preserves sale totals across bundled lines. Unmatched sales have no effect on profit. Held items are excluded from available stock. Cardex provides set art, not sealed product photos.

Run `uv run python smoke.py` with Chrome installed for isolated browser tests. The snapshot-specific test checks the initial December 2026 data.

## Era and series

Era groups related Cardex sets across regions. Series / set selects an individual expansion or promo series. Catalogue sections use Cardex set release dates. For promo collections this is the start of the promo series, which can precede the release of a particular box.

The December 2026 backfill in `classify.py` only fills blank series. It uses the product IDs in `seed.py`. Sources include the [French tin catalogue](https://www.pokepedia.fr/Pokébox), [Paldea Legends](https://www.pokepedia.fr/Boîte_Légendes_de_Paldea_Koraidon-ex) and Cardex set and card indexes. Mixed packs are grouped by the expansion associated with the featured card, or by the anniversary product family. These groupings do not imply that every booster belongs to that set.

| Product | Series and reference |
| --- | --- |
| Samurott and Decidueye tins | EB10 Astres Radieux (SWSH 238–239) |
| Paldea Legends | EV1 Écarlate et Violet (SVP 028–029) |
| Charizard ex | EV3 Flammes Obsidiennes (SVP 056) |
| Roaring Moon ex and Iron Valiant ex | EV4 Faille Paradoxe (SVP 067–068) |
| Palafin ex | Twilight Masquerade |
| Lillie Premium Tournament | Journey Together |
| Galarian bird and Hisuian Typhlosion tin | Astral Radiance |
| First Partner case | 30th Celebration |
| First Partner illustration collection Series 2 | ME5.5 30th Celebration (MEP) |
| Gyarados ex | Likely Scarlet & Violet 045, subject to confirmation |

The French product names in `product_names.py` use the stable Produit ID. Run `uv run python standardize.py` once for an older local database. The script takes a backup before renaming matching rows and preserves photo links. Run `uv run python cache_logos.py` to cache the series logos for offline use.

## Product photos

Click a thumbnail in Stock, Purchases, Sales & profit, or Catalogue to enlarge it or add a personal photo. Personal photos apply to the same product name, language and set across purchases and sales. They are resized and saved in the local SQLite database. Remove a personal photo to restore the default. Supported files are JPEG, PNG and WebP up to 25 MB and 32 megapixels.

Default photos use TCGplayer product IDs matched against the public TCGCSV product catalogue. The enlarged viewer indicates when a French product has English reference packaging. The viewer identifies representative variants. Unmatched items retain set artwork and an Add photo action. The mappings in `product_photos.json` contain names, set IDs, reference titles and image IDs only.

Run `uv run python photos.py` to rebuild the local image cache in `static/product-images/`. The app uses the public TCGplayer image URL when a matched photo is missing from the cache. No market prices are imported.

Series labels and logos follow the purchase language. For French names and logos run `uv run python french_logos.py` after caching the Cardex set index. TCGdex supplies French metadata and Pokécardex supplies the Règne Delta logo. The era code follows the local expansion numbering, with half steps for special expansions and Promo for promo sets. Japanese sets retain their printed codes.

Supplier uses the Achats seller when present, with the purchase platform below it if different. Purchase references remain searchable and appear when editing a purchase or selecting a lot for a sale. Sales link to the exact local lot to preserve cost and quantity calculations.
