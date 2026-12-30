import tempfile
from pathlib import Path
from openpyxl import Workbook
import threading
from playwright.sync_api import sync_playwright
from werkzeug.serving import make_server
from main import app

with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
    app.config['DATABASE']=folder+'/test.sqlite'
    server=make_server('127.0.0.1',0,app)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page()
    page.set_default_timeout(4000)
    page.on('pageerror',lambda err:print('ERROR',err))
    page.goto(f'http://127.0.0.1:{server.server_port}')
    # Use a fixed external catalogue so the search test also works offline.
    page.route('**/api/sealed',lambda route:route.fulfill(json=[
        dict(name='ETB Évolutions à Paldea',kind='ETB',lang='FR',setid='sv2'),
        dict(name='ETB Flammes Obsidiennes',kind='ETB',lang='FR',setid='sv3'),
        dict(name='Obsidian Flames Booster Box',kind='Display',lang='EN',setid='sv3')]))
    page.route('**/api/sealed/search',lambda route:route.fulfill(json=[
        dict(name='Wild Force Booster Pack',kind='Booster',lang='JP',setid='jp/SV5K',provider='Price Tracker')]))
    page.click('#add')
    page.select_option('#setid','sv3')
    page.focus('#productSearch')
    page.wait_for_selector('#productMatches .lotResult')
    assert page.locator('#productMatches .lotResult').count()==2
    assert 'Paldea' not in page.inner_text('#productMatches')
    page.select_option('[name=lang]','FR')
    page.focus('#productSearch')
    assert page.locator('#productMatches .lotResult').count()==1
    page.click('#clearProductSet')
    assert page.locator('#productMatches .lotResult').count()==2
    page.fill('#setSearch','Paldea Evolved')
    page.focus('#productSearch')
    assert page.locator('#productMatches .lotResult').count()==1
    assert 'Paldea' in page.inner_text('#productMatches')
    page.fill('#setSearch','')
    page.fill('#productSearch','etb ev03 obsidienes')
    page.wait_for_selector('#productMatches .lotResult')
    page.press('#productSearch','Enter')
    assert page.input_value('[name=name]')=='ETB Flammes Obsidiennes'
    assert page.input_value('[name=lang]')=='FR'
    assert page.input_value('[name=kind]')=='ETB'
    assert page.input_value('#setid')=='sv3'
    page.click('#close')
    page.click('#add')
    page.select_option('[name=lang]','JP')
    page.fill('#productSearch','Wild Force')
    page.click('#onlineProduct')
    page.locator('#productMatches .lotResult').first.click()
    assert page.input_value('[name=kind]')=='Booster'
    assert page.input_value('#setid')=='jp/SV5K'
    page.click('#close')
    page.click('#add')
    page.select_option('[name=lang]','FR')
    assert 'Règne Delta' in page.locator('#setid option:checked').inner_text()
    for lang in ('FR','JP','EN'):
        page.select_option('[name=lang]',lang)
        ids=page.locator('#setid option').evaluate_all('opts=>opts.slice(1).map(x=>x.value)')
        assert ids and all(i.startswith('jp/')==(lang=='JP') for i in ids)
        dates=page.locator('#setid option').all_inner_texts()[1:]
        dates=[x.rsplit(' · ',1)[-1] for x in dates]
        assert dates==sorted(dates,reverse=True)
        assert page.input_value('#setid')==ids[0]
    page.fill('#setSearch','Obsidian Flames')
    page.select_option('#setid','sv3')
    page.select_option('[name=lang]','FR')
    assert 'Flammes Obsidiennes' in page.locator('#setid option:checked').inner_text()
    page.click('#close')
    page.click('nav button:last-child')
    page.locator('[data-new]').first.click()
    page.fill('[name=name]','Test booster')
    page.select_option('[name=kind]','Display Bundle')
    page.select_option('[name=lang]','EN')
    page.fill('[name=qty]','3')
    page.fill('[name=cost]','30')
    page.fill('[name=supplier]','Test shop')
    page.click('#save')
    from PIL import Image
    sample=folder+'/sample.png'
    Image.new('RGB',(72,90),'blue').save(sample)
    assert page.locator('.supplier').inner_text()=='Test shop'
    page.click('.photo')
    page.set_input_files('#photoFile',sample)
    page.wait_for_selector('#restorePhoto')
    page.click('#dismissPhoto')
    page.click('.sell')
    assert page.inner_text('#saleKind')=='Display Bundle'
    sold=page.input_value('[name=day]')
    page.fill('[name=source]','Vinted')
    page.fill('[name=gross]','25')
    page.fill('[name=fees]','3')
    page.click('#save')
    page.wait_for_selector('.bar')
    assert '€12.00' in page.inner_text('#stats')
    assert page.locator('tbody td').all_inner_texts()[5:7]==[sold,'Vinted']
    assert page.locator('.typeTag').inner_text()=='Display Bundle'
    assert page.locator('td.language').inner_text()=='EN'
    page.select_option('#productType','Display Bundle')
    page.click('.photo')
    page.wait_for_selector('#restorePhoto')
    assert page.locator('#photoFrame img').evaluate('(img)=>img.naturalHeight===90')
    page.once('dialog',lambda d:d.accept())
    page.click('#restorePhoto')
    page.wait_for_selector('#restorePhoto',state='hidden')
    page.click('#dismissPhoto')
    page.click('.edit')
    page.on('dialog',lambda d:d.accept())
    page.click('#undo')
    page.wait_for_selector('.empty')
    page.click('[data-page=purchases]')
    page.wait_for_selector('text=3 / 3')
    page.set_viewport_size(dict(width=380,height=800))
    assert page.evaluate('document.body.scrollWidth<=innerWidth')
    book=Workbook()
    book.active.title='Produit List'
    book.active.append(['ID Produit','Nom','Extension'])
    book.active.append(['p1','Test ETB','base1'])
    buys=book.create_sheet('Achats')
    buys.append(['ID Achat','Date','ID Produit','Quantité','Prix total'])
    buys.append(['a1','02/02/2026','p1',3,'100,00 €'])
    buys.append(['a2','02/02/2026','sleeves',1,10])
    sales=book.create_sheet('Ventes')
    sales.append(['ID Achat','Date','Prix vente','Frais'])
    sales.append(['a1','03/02/2026',50,2])
    sales.append(['bad','03/02/2026',50,2])
    buys.append([0,'02/02/2026','Ignored',1,10])
    sales.append(['0','03/02/2026',25,0])
    filename=folder+'/test.xlsx'
    book.save(filename)
    app.config['WORKBOOK']=folder+'/sheet.xlsx'
    page.click('a[href="/import"]')
    page.set_input_files('[name=file]',filename)
    page.click('button:has-text("Read workbook")')
    page.click('[value=preview]')
    page.wait_for_selector('text=Unmatched purchase bad')
    for i in (1,2):
        page.locator('details').nth(i).locator('summary').click()
        page.check(f'[name=skip{i}_3]')
    page.click('[value=preview]')
    assert '1 purchases · 1 sales' in page.inner_text('#review')
    page.click('[value=commit]')
    page.wait_for_selector('td:has-text("Test ETB")')
    page.click('[data-page=sales]')
    page.wait_for_selector('text=€14.67')
    browser.close()
    server.shutdown()

if Path('data/google.json').exists():
    from main import connect
    from seed import seed
    from review import audit
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
        app.config['DATABASE']=folder+'/review.sqlite'
        db=connect(app.config['DATABASE'])
        seed(db)
        audit(db)
        db.close()
        server=make_server('127.0.0.1',0,app)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=p.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page()
        page.on('dialog',lambda d:d.accept())
        page.set_default_timeout(5000)
        page.goto(f'http://127.0.0.1:{server.server_port}')
        page.wait_for_selector('.sell')
        assert page.locator('#content.pricing').is_visible()
        assert page.input_value('#sort')=='Set · newest first'
        page.click('#toggleMarket')
        assert page.input_value('#sort')=='Set · newest first'
        assert page.locator('.lotLink').first.is_visible()
        for label in ['Set · newest first','Set · oldest first','Highest total gain','Lowest total gain','Highest gain %','Lowest gain %','Highest gain per unit','Lowest gain per unit']:
            page.select_option('#sort',label=label)
            values=page.evaluate("""label => [...document.querySelectorAll('[data-stock]')].map(btn=>{
              const r=stockByProduct(lots).find(p=>p.id===+btn.dataset.stock);
              if(label.startsWith('Set'))return bySet[r.setid]?.date||null;
              if(!r.market)return null;
              const amount=r.market.low*r.left-r.remaining;
              if(label.endsWith('%'))return r.remaining?amount/r.remaining:null;
              return label.endsWith('unit')?amount/r.left:amount;
            })""",label)
            known=[v for v in values if v is not None]
            assert values==sorted(known,reverse=label.startswith('Highest') or 'newest' in label)+[None]*(len(values)-len(known)),label
        page.select_option('#sort',index=0)
        print(page.inner_text('#stats'))
        page.locator('.photo:has(> img)').first.click()
        page.wait_for_function("document.querySelector('#photoFrame img')?.naturalWidth > 0")
        page.click('#dismissPhoto')
        page.select_option('#filter',label='Multiple lots')
        group=page.locator('tr').filter(has_text='ETB Héros Transcendants – Dracolosse')
        assert group.locator('.average').inner_text()=='€78.00'
        assert group.locator('.pill').inner_text()=='5'
        group.locator('.lotLink').click()
        page.wait_for_selector('#selection:not([hidden])')
        assert page.locator('tbody tr').count()==2
        page.reload()
        page.wait_for_selector('#selection:not([hidden])')
        assert page.locator('tbody tr').count()==2
        page.click('#allPurchases')
        page.wait_for_selector('#selection',state='hidden')
        page.select_option('#filter',label='All purchases')
        page.select_option('#era',label='Mega Evolution')
        assert page.locator('tbody tr').count()==35
        assert not page.locator('#series option[value=svp]').count()
        page.select_option('#series','me55')
        assert 'Case Premiers Partenaires' in page.inner_text('tbody')
        assert 'Coffret Premiers Partenaires – Série 2' in page.inner_text('tbody')
        page.select_option('#era',label='Sword & Shield')
        page.select_option('#series','swsh10')
        page.click('#add')
        assert page.input_value('#setid')=='swsh10'
        assert 'Typhlosion' in page.inner_text('#productMatches')
        assert 'Règne Delta' not in page.inner_text('#productMatches')
        page.click('#close')
        assert 'Oiseau Légendaire' in page.inner_text('tbody')
        assert 'Typhlosion' in page.inner_text('tbody')
        assert page.locator('tbody .seriesCell img').count()==4
        assert page.locator('tbody .position').all_inner_texts()==['EB10']*4
        assert page.locator('tbody .seriesCell').all_inner_texts()==['']*4
        assert page.locator('tbody .seriesCell img[alt="Astres Radieux"]').count()==4
        assert page.locator('tbody .language').all_inner_texts()==['FR']*4
        assert page.locator('.photo span:text-is("EN")').count()==0
        assert 'Duopack' in page.inner_text('tbody')
        page.click('nav button:last-child')
        page.select_option('#era',label='Scarlet & Violet')
        assert page.locator('.collection').count()==1
        groups=page.locator('.seriesGroup')
        ids=groups.evaluate_all('(groups)=>groups.map(g=>g.dataset.series)')
        assert len(ids)==len(set(ids))>1
        assert '2025' in groups.first.locator('h3').inner_text()
        assert page.locator('.seriesGroup[data-series="sv1"] article').count()>=2
        page.select_option('#sort',label='Earliest release')
        assert '2023' in groups.first.locator('h3').inner_text()
        page.select_option('#filter',label='Japanese')
        page.select_option('#era',label='Sword & Shield')
        assert page.locator('#series option[value="jp/S4"]').count()==1
        page.click('[data-page=sales]')
        page.click('#add')
        assert page.locator('#lotSearch').evaluate('el=>el===document.activeElement')
        assert page.is_disabled('#save')
        results=page.locator('#lotMatches [role=option]')
        page.fill('#lotSearch','Miascarade')
        assert not results.filter(has_text='Miascarade').count()
        assert 'Similar spelling' in results.first.inner_text()
        page.fill('#lotSearch','zzzzzzzz')
        assert results.count()==0
        page.press('#lotSearch','Enter')
        assert page.is_disabled('#save')
        page.fill('#lotSearch','regne delta etb')
        assert 'ETB Règne Delta' in results.first.inner_text()
        page.fill('#lotSearch','ETB ME 02,5 dracolose')
        assert results.count()==2
        page.press('#lotSearch','ArrowDown')
        chosen=results.nth(1).inner_text().replace('Similar spelling\n','')
        page.press('#lotSearch','Enter')
        assert chosen==page.inner_text('#lotSelected .lotResult')
        assert page.is_enabled('#save')
        page.click('#changeLot')
        assert page.is_disabled('#save')
        page.fill('#lotSearch','ETB FR nuit')
        assert results.count()==1
        page.press('#lotSearch','Escape')
        if page.is_visible('#lotSearch'):
            page.click('#close')
        page.select_option('#era',label='Sword & Shield')
        page.select_option('#series','pgo')
        assert page.locator('tbody tr').count()==8
        assert page.locator('.bar').count()>0
        assert '€155.49' in page.inner_text('#stats')
        page.click('#reset')
        page.wait_for_selector('.issue')
        print(page.inner_text('#stats'),page.inner_text('#review summary'))
        assert page.locator('td .warn').count()==10
        assert page.locator('[data-link]').count()==1
        page.click('[data-link="110"]')
        page.fill('#lotSearch','palmaval')
        page.locator('#lotMatches [role=option]').filter(has_text='#110').click()
        page.click('#save')
        page.wait_for_selector('text=€3,277.89')
        page.click('[data-confirm="123"]')
        page.wait_for_selector('[data-confirm="123"]',state='detached')
        page.click('[data-page=stock]')
        group.locator('.sell').click()
        assert page.locator('#lotMatches [role=option]').count()==2
        assert page.input_value('[name=lot]')==''
        page.locator('#lotMatches [role=option]').filter(has_text='€80.00').click()
        page.fill('[name=qty]','2')
        page.fill('[name=gross]','190')
        page.fill('[name=source]','In person')
        page.click('#save')
        page.wait_for_selector('h1:has-text("Sales")')
        page.click('[data-page=stock]')
        assert page.input_value('#sort')=='Set · newest first'
        assert group.locator('[data-label="Avg. unit cost"]').inner_text()=='€76.67'
        assert group.locator('.pill').inner_text()=='3'
        page.set_viewport_size(dict(width=390,height=800))
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        table = page.locator('#content.pricing .scroll')
        table.wait_for()
        for expanded in (False, True):
            page.locator('.offers').evaluate_all('(items, open) => items.forEach(d => d.open = open)', expanded)
            for width in (390, 1024, 1200, 1440):
                page.set_viewport_size(dict(width=width, height=800))
                assert table.evaluate('el => el.scrollWidth <= el.clientWidth'), (width, expanded)
        page.click('#toggleMarket')
        assert group.locator('.average').inner_text()=='€76.67'
        browser.close()
        server.shutdown()
