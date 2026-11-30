from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000})
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.evaluate('''() => {
      localStorage.setItem(STORAGE_KEY,JSON.stringify([{id:'legacy-service',version:1,day:today,team:'GOOP006M',substation:'SE XAV',team_type:'Poda',service:'PODA MT/LV',ose:'600123',priority:'media',review:'revisar',notes:''}]));return load();
    }''')
    select=page.get_by_role('combobox',name='Validação de GOOP006M, OSE 600123',exact=True)
    assert select.input_value()=='revisar'
    assert page.locator('.calendar-card').evaluate('(el)=>getComputedStyle(el).backgroundColor')=='rgb(255, 255, 255)'
    for value,label in [('coerente','Ok'),('revisar','Incoerente'),('improcedente','Improcedente')]:
        select.select_option(value)
        page.wait_for_function('(value)=>JSON.parse(localStorage.getItem("man-rd-ptp-v1"))[0].review===value',arg=value)
        page.reload();select.wait_for()
        assert select.input_value()==value
        assert label in page.locator('.calendar-service-status').inner_text()
    page.locator('.calendar-service').click()
    assert 'Improcedente' in page.locator('#service-details').inner_text()
    page.locator('#details-edit').click()
    assert page.locator('#review').input_value()=='improcedente'
    page.locator('#review').select_option('coerente')
    page.locator('#save').click()
    page.locator('#editor').wait_for(state='hidden')
    assert select.input_value()=='coerente'
    assert page.locator('#pending').inner_text()=='0'
    page.locator('.calendar-day.today').screenshot(path='.runtime/ptp-light-card.png')
    assert not errors,errors
    browser.close()
print('Validation passed: legacy data, light colors, all three classifications, persistence and editor sync.')
