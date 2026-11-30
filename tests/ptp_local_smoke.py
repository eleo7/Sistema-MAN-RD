from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    context=browser.new_context()
    page=context.new_page()
    api_requests=[]
    page.on('request',lambda req: api_requests.append(req.url) if '/api/ptp' in req.url else None)
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.wait_for_function("document.getElementById('total').textContent==='0'")
    assert not page.locator('#ptp-message').is_visible()
    page.get_by_role('button',name='+ Novo serviço').click()
    for key,value in {'team':'RD 01','substation':'SE Centro','team_type':'Linha viva','service':'Inspeção'}.items():
        page.locator('#'+key).fill(value)
    # Failed writes preserve the form and do not report success.
    page.evaluate("() => {window.originalSet = Storage.prototype.setItem; Storage.prototype.setItem = function(){throw new Error('quota')};}")
    page.get_by_role('button',name='Salvar serviço').click()
    page.locator('#form-message').filter(has_text='Não foi possível salvar').wait_for()
    assert page.locator('#service').input_value()=='Inspeção'
    page.evaluate('() => {Storage.prototype.setItem = window.originalSet;}')
    page.get_by_role('button',name='Salvar serviço').click()
    page.locator('#editor').wait_for(state='hidden')
    page.locator('.day-event').wait_for()
    second=context.new_page();second.goto(page.url)
    second.locator('.day-event').wait_for()
    with page.expect_download() as download:
        page.get_by_role('button',name='Exportar backup').click()
    path=download.value.path()
    backup=Path(path).read_bytes()
    page.on('dialog',lambda dialog:dialog.accept())
    # Importing an identical backup is idempotent.
    page.locator('#backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':backup})
    page.locator('#ptp-message').filter(has_text='sucesso').wait_for()
    assert page.locator('.day-event').count()==1
    # Invalid backup cannot erase existing data.
    page.locator('#backup-file').set_input_files({'name':'bad.json','mimeType':'application/json','buffer':b'[{"day":"invalid"}]'})
    page.locator('#ptp-message').filter(has_text='Não foi possível importar').wait_for()
    assert page.locator('.day-event').count()==1
    page.get_by_role('button',name='Excluir',exact=True).click()
    page.locator('.day-event').wait_for(state='detached')
    second.locator('.day-event').wait_for(state='detached')
    page.locator('#backup-file').set_input_files({'name':'backup.json','mimeType':'application/json','buffer':backup})
    page.locator('.day-event').wait_for()
    page.reload();page.locator('.day-event').wait_for()
    assert not api_requests
    browser.close()
print('Local PTP passed: no API/database, quota recovery, persistence, backup round-trip, invalid backup, duplicate import, cross-tab updates.')
