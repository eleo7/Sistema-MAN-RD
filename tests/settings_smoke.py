from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    context=browser.new_context(viewport={'width':1440,'height':1000})
    page=context.new_page();errors=[];writes=[];authorized=False
    page.on('pageerror',lambda error:errors.append(str(error)))
    def api(route):
        global authorized
        req=route.request
        if req.url.endswith('/settings/access'):
            if req.method=='GET':route.fulfill(json={'authorized':authorized});return
            if req.method=='DELETE':authorized=False;route.fulfill(json={'ok':True});return
            if req.headers.get('x-mural-token')=='editor':authorized=True;route.fulfill(json={'ok':True});return
            route.fulfill(status=401,json={'error':'Chave inválida'});return
        if req.method!='GET':
            assert authorized
            writes.append(req.url)
        if req.url.endswith('/dashboard'):route.fulfill(json={'dashboard':None})
        elif req.url.endswith('/ptp/import'):route.fulfill(json={'inserted':1,'duplicates':0,'conflicts':[]})
        elif '/api/ptp' in req.url:route.fulfill(json={'events':[],'next':None,'event':req.post_data_json if req.method!='GET' else None})
        else:route.fulfill(json={'posts':[],'id':'test'})
    context.route('**/api/**',api)
    page.goto('http://127.0.0.1:5001/')
    page.click('#settings-open');page.fill('#settings-token','wrong');page.get_by_role('button',name='Aplicar em todos os menus').click();page.locator('#settings-access-status').filter(has_text='Chave inválida').wait_for();assert page.evaluate('AppSettings.token()')==''
    page.fill('#settings-token','editor');page.get_by_role('button',name='Aplicar em todos os menus').click();page.locator('#settings-access-status').filter(has_text='30 dias').wait_for()
    assert page.locator('#settings-token').input_value()==''
    page.fill('#settings-actor','Leonardo');page.click('#settings-save-actor');assert page.evaluate('AppSettings.actor()')=='Leonardo'
    page.select_option('#settings-theme','dark');assert page.locator('html').get_attribute('data-theme')=='dark'
    page.click('#settings-close');page.locator('#mural summary').click();page.fill('#content-title','Teste');page.get_by_role('button',name='Adicionar ao mural',exact=True).click();page.locator('#home-feedback').filter(has_text='publicado').wait_for()
    page.locator('#relatorios summary').click();page.get_by_role('button',name='Publicar indicadores',exact=True).click();page.locator('#dashboard-feedback').filter(has_text='publicados').wait_for()
    page.goto('http://127.0.0.1:5001/cronograma-ptp');page.wait_for_function('AppSettings.hasAccess()');assert page.locator('html').get_attribute('data-theme')=='dark'
    page.click('#new')
    for field,value in {'team':'RD A','substation':'CAM 01','team_type':'Poda','service':'PODA'}.items():page.fill('#'+field,value)
    page.click('#save');page.locator('#editor').wait_for(state='hidden')
    page.evaluate("localStorage.setItem('man-rd-home-v1',JSON.stringify([{title:'Antigo',text:'',link:'',image:''}]))")
    page.goto('http://127.0.0.1:5001/oficio-amma');page.click('#settings-open');page.on('dialog',lambda dialog:dialog.accept());page.click('#settings-publish-mural');page.locator('#settings-mural-feedback').filter(has_text='1 conteúdos publicados').wait_for()
    page.select_option('#settings-theme','blue');page.click('#settings-close');page.reload();assert page.locator('html').get_attribute('data-theme')=='blue'
    page.set_viewport_size({'width':390,'height':844});assert page.locator('#settings-open').is_visible();page.click('#settings-open');assert page.locator('#settings-dialog').is_visible();assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    page.select_option('#settings-theme','system');page.emulate_media(color_scheme='dark');page.wait_for_function("document.documentElement.dataset.theme==='dark'")
    page.click('#settings-forget');assert page.evaluate('AppSettings.token()')=='';page.click('#settings-close');page.reload();assert page.evaluate('AppSettings.token()')==''
    assert not errors,errors
    assert any('/dashboard' in url for url in writes) and any('/api/ptp' in url for url in writes)
    browser.close()
print('Settings passed: key validation, cross-menu access, centralized migration, logout, themes, persistence and mobile dialog.')
