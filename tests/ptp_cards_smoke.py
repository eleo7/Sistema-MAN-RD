from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000},locale='pt-BR')
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.evaluate('''() => {
      const records=Array.from({length:20},(_,i)=>({id:crypto.randomUUID(),version:1,day:today,team:'GOOP'+String(i+1).padStart(3,'0')+'M',substation:'SE_XAV',ose:String(6000000000+i),team_type:'Poda',service:'PODA MT/LV — Manutenção da rede',priority:['baixa','media','alta','urgente'][i%4],review:['pendente','coerente','revisar'][i%3],notes:i%3===2?'Conferir recursos':'Nota de teste'}));
      localStorage.setItem(STORAGE_KEY,JSON.stringify(records));return load();
    }''')
    assert page.locator('.calendar-service').count()==20
    stack=page.locator('.calendar-day.today .day-card-list')
    assert stack.evaluate('(el)=>el.scrollHeight > el.clientHeight')
    last=page.locator('.calendar-service').last
    last.click()
    page.get_by_role('dialog',name='GOOP020M').wait_for()
    assert '6000000019' in page.locator('#service-details').inner_text()
    assert 'PODA MT/LV' in page.locator('#service-details').inner_text()
    page.get_by_role('button',name='Editar serviço',exact=True).click()
    assert page.locator('#ose').input_value()=='6000000019'
    page.locator('#service').fill('Serviço alterado pelo cartão')
    page.locator('#review').select_option('coerente')
    page.get_by_role('button',name='Salvar serviço',exact=True).click()
    page.locator('#editor').wait_for(state='hidden')
    last=page.locator('.calendar-service').filter(has_text='GOOP020M')
    assert '✓ Ok' in last.inner_text()
    assert 'Serviço alterado pelo cartão' in last.inner_text()
    page.reload();last=page.locator('.calendar-service').filter(has_text='GOOP020M');last.wait_for()
    last.focus();page.keyboard.press('Enter')
    page.locator('#details-dialog').wait_for(state='visible')
    assert 'Serviço alterado pelo cartão' in page.locator('#service-details').inner_text()
    page.keyboard.press('Escape')
    page.locator('#details-dialog').wait_for(state='hidden')
    page.evaluate('window.scrollTo(0,0)')
    Path('.runtime').mkdir(exist_ok=True)
    page.screenshot(path='.runtime/ptp-cards.png',full_page=True)
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.locator('.calendar-service').first.click()
    page.locator('#details-dialog').wait_for(state='visible')
    assert page.locator('#details-edit').is_visible()
    assert not errors,errors
    browser.close()
print('Cards passed: 20 services, day scrolling, details, edit, persistence, keyboard and mobile.')
