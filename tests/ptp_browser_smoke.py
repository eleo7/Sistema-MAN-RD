"""Exercise the running local app; creates then removes one uniquely named service."""
from pathlib import Path
from uuid import uuid4
from playwright.sync_api import sync_playwright

out=Path(__file__).resolve().parents[1]/'.runtime'
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1100},locale='pt-BR')
    errors=[]
    page.on('pageerror',lambda err: errors.append(str(err)))
    page.goto('http://127.0.0.1:5000/')
    page.get_by_role('link',name='Cronograma PTP').click()
    page.wait_for_function("document.getElementById('total').textContent !== '—'")
    page.get_by_role('button',name='+ Novo serviço').click()
    team='Teste PTP '+str(uuid4())[:8]
    page.locator('#team').fill(team)
    page.locator('#substation').fill('SE Goiânia')
    page.locator('#team_type').fill('Linha viva')
    page.locator('#service').fill('Inspeção de alimentador — teste automatizado')
    page.get_by_role('button',name='Verificar coerência').click()
    page.locator('#form-message').filter(has_text='nenhuma duplicidade').wait_for()
    page.get_by_role('button',name='Salvar serviço').click()
    page.locator('#editor').wait_for(state='hidden')
    page.locator('.day-event').filter(has_text=team).wait_for()
    page.reload()
    page.locator('.day-event').filter(has_text=team).wait_for()
    page.get_by_role('button',name='+ Novo serviço').click()
    page.locator('#team').fill(team)
    page.locator('#substation').fill('SE Outra')
    page.locator('#team_type').fill('Poda')
    page.locator('#service').fill('Outro serviço')
    page.get_by_role('button',name='Salvar serviço').click()
    page.locator('#form-message').filter(has_text='Conflito').wait_for()
    assert page.locator('#service').input_value()=='Outro serviço'
    page.locator('#close').click()
    card=page.locator('.day-event').filter(has_text=team)
    card.get_by_role('button',name='Editar').click()
    page.locator('#review').select_option('revisar')
    page.locator('#notes').fill('Conferir recursos disponíveis')
    page.get_by_role('button',name='Salvar serviço').click()
    page.locator('#editor').wait_for(state='hidden')
    page.locator('.day-event').filter(has_text='Necessita revisão').wait_for()
    page.screenshot(path=str(out/'ptp-desktop.png'),full_page=True)
    page.set_viewport_size({'width':390,'height':844})
    page.screenshot(path=str(out/'ptp-mobile.png'),full_page=True)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    page.on('dialog',lambda dialog:dialog.accept())
    card.get_by_role('button',name='Excluir').click()
    card.wait_for(state='detached')
    assert not errors,errors
    browser.close()
print('PTP browser passed: navigation, create, persist/reload, conflict/data preservation, edit, delete, mobile.')
