from datetime import datetime
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
record=dict(id='example',version=1,day=datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat(),team='RD A',substation='CAM 01',team_type='Poda',service='PODA',priority='media',review='pendente',notes='',ose='123',execution='programado')
writes=[];authorized=False
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);context=browser.new_context();page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def api(route):
        global record,authorized
        req=route.request;path=urlsplit(req.url).path
        if req.url.endswith('/settings/access'):
            if req.method=='GET':route.fulfill(json={'authorized':authorized});return
            if req.method=='DELETE':authorized=False;route.fulfill(json={'ok':True});return
            if req.headers.get('x-mural-token')=='editor':authorized=True;route.fulfill(json={'ok':True});return
            route.fulfill(status=401,json={'error':'Chave inválida'});return
        if path.endswith('/revision'):route.fulfill(json={'revision':str(record['version'])});return
        if req.method=='GET':route.fulfill(json={'events':[record],'next':None});return
        assert authorized
        assert req.headers.get('x-ptp-actor')=='Leonardo'
        raw=req.post_data_json;writes.append(raw)
        if raw['version']!=record['version']:route.fulfill(status=409,json={'error':'O serviço foi alterado por outro usuário.'});return
        record={**raw,'version':record['version']+1};route.fulfill(json={'event':record})
    context.route('**/api/**',api);page.goto('http://127.0.0.1:5003/cronograma-ptp');select=page.locator('.card-validation');select.wait_for()
    select.select_option('coerente');page.locator('.card-validation-feedback').filter(has_text='Aplique sua chave').wait_for();assert select.input_value()=='pendente';assert not writes
    page.get_by_role('button',name='Configurar acesso',exact=True).click();page.fill('#settings-token','editor');page.get_by_role('button',name='Aplicar em todos os menus').click();page.locator('#settings-access-status').filter(has_text='30 dias').wait_for();page.click('#settings-close')
    select.select_option('coerente');page.locator('.card-validation-feedback').filter(has_text='Salve seu nome').wait_for();assert not writes
    page.get_by_role('button',name='Configurar acesso',exact=True).click();page.fill('#settings-actor','Leonardo');page.click('#settings-save-actor');page.click('#settings-close')
    for value,label in [('coerente','Ok'),('revisar','Incoerente'),('improcedente','Improcedente')]:
        select.select_option(value);page.locator('.card-validation-feedback').filter(has_text='Validação salva: '+label).wait_for();assert select.input_value()==value
    assert record['version']==4
    other=browser.new_context().new_page();other.route('**/api/**',api);other.goto(page.url);other.locator('.card-validation').wait_for();assert other.locator('.card-validation').input_value()=='improcedente'
    record['version']=5
    select.select_option('coerente');page.locator('.card-validation-feedback').filter(has_text='outro usuário').wait_for();assert select.input_value()=='improcedente';assert record['review']=='improcedente'
    assert not errors,errors;browser.close()
print('Validation passed: missing key/name guidance, settings shortcut, all review states, consecutive version updates, second browser and conflict handling.')
