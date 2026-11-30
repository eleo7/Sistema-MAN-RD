from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000},locale='pt-BR')
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.evaluate('''() => {
      const base={version:1,team:'RD A',substation:'GOL 25',team_type:'Poda',service:'Inspeção',priority:'media',review:'coerente',notes:''};
      localStorage.setItem(STORAGE_KEY,JSON.stringify([{...base,id:'old',ose:'101',day:'2026-11-30'},{...base,id:'next',ose:'102',day:'2026-12-01',execution:'em_execucao'},{...base,id:'later',ose:'103',day:'2026-12-07',execution:'cancelado'}]));
      selected='2026-11-30';month='2026-11';return load();
    }''')
    assert page.locator('#total').inner_text()=='1'
    assert 'Programado' in page.locator('.calendar-service').inner_text()
    page.locator('#view-week').click()
    assert page.locator('#week-range').inner_text()=='30/11/2026 a 06/12/2026'
    assert page.locator('.week-service').count()==2
    assert page.locator('#total').inner_text()=='2'
    assert 'Em execução' in page.locator('#week-table').inner_text()
    page.locator('#filter-execution').select_option('em_execucao')
    assert page.locator('.week-service').count()==1
    page.locator('.week-service').click()
    assert 'Em execução' in page.locator('#service-details').inner_text()
    page.locator('#details-edit').click()
    assert page.locator('#execution').input_value()=='em_execucao'
    page.locator('#execution').select_option('concluido')
    page.locator('#save').click()
    page.locator('#editor').wait_for(state='hidden')
    page.locator('#filter-execution').select_option('concluido')
    assert page.locator('.week-service').count()==1
    assert page.evaluate("readRecords().find(e=>e.id==='next').review")=='coerente'
    page.locator('#clear-filters').click()
    page.locator('#next').click()
    page.wait_for_function("document.getElementById('week-range').textContent==='07/12/2026 a 13/12/2026'")
    assert page.locator('.week-service').count()==1
    assert 'Cancelado' in page.locator('.week-service').inner_text()
    page.locator('#previous').click()
    page.wait_for_function("document.getElementById('week-range').textContent==='30/11/2026 a 06/12/2026'")
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.reload()
    assert page.evaluate("readRecords().find(e=>e.id==='next').execution")=='concluido'
    assert page.evaluate("readRecords().find(e=>e.id==='old').execution")=='programado'
    assert not errors,errors
    browser.close()
print('Weekly view passed: cross-month week, execution filter/edit/persistence, independent review, legacy records, navigation and mobile.')
