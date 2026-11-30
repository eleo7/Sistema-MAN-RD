import csv
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000},locale='pt-BR')
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.evaluate('''() => {
      const records=Array.from({length:60},(_,i)=>({id:'filter-'+i,version:1,day:today,team:i%2?'RD B':'RD A',substation:i%3?'ATL 20':'GOL 25',ose:String(6000000000+i),team_type:'Poda',service:'Inspeção '+i,priority:i%2?'baixa':'alta',review:i%4?'pendente':'coerente',notes:i===0?'=SUM(1,2)':''}));
      localStorage.setItem(STORAGE_KEY,JSON.stringify(records));return load();
    }''')
    assert page.locator('#total').inner_text()=='60'
    page.locator('#filter-team').select_option('RD A')
    page.locator('#filter-substation').select_option('GOL 25')
    page.locator('#filter-priority').select_option('alta')
    page.locator('#filter-review').select_option('coerente')
    assert page.locator('.calendar-service').count()==5
    assert page.locator('#total').inner_text()=='5'
    assert '5 de 60' in page.locator('#filter-summary').inner_text()
    page.locator('#filter-search').fill('6000000000')
    assert page.locator('.calendar-service').count()==1
    with page.expect_download() as download:
        page.locator('#export-filtered').click()
    rows=list(csv.reader(Path(download.value.path()).read_text(encoding='utf-8-sig').splitlines(),delimiter=';'))
    assert len(rows)==2 and rows[1][3]=='6000000000'
    assert rows[1][-1]=="'=SUM(1,2)"
    page.locator('#clear-filters').click()
    page.locator('#filter-search').fill('inspecao')
    assert page.locator('.calendar-service').count()==60
    page.locator('#view-list').click()
    assert not page.locator('#calendar-view').is_visible()
    assert page.locator('#agenda-body tr').count()==50
    page.locator('#agenda-next').click()
    assert page.locator('#agenda-body tr').count()==10
    page.locator('#agenda-sort').select_option('priority')
    assert 'Alta' in page.locator('#agenda-body tr').first.inner_text()
    page.locator('#agenda-body tr').first.get_by_role('button',name='Visualizar').click()
    page.locator('#details-dialog').wait_for(state='visible')
    page.locator('#details-close').click()
    page.locator('#filter-search').fill('sem resultado possível')
    assert 'Nenhum serviço encontrado' in page.locator('#agenda-body').inner_text()
    assert page.locator('#export-filtered').is_disabled()
    page.locator('#clear-filters').click()
    page.evaluate('window.scrollTo(0,0)')
    page.screenshot(path='.runtime/ptp-refined-list.png',full_page=False)
    page.locator('#view-calendar').click()
    page.screenshot(path='.runtime/ptp-refined-calendar.png',full_page=False)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors,errors
    browser.close()
print('Filters passed: combined filters, accent-insensitive search, counters, CSV safety, list pagination/sorting/details, empty state and mobile.')
