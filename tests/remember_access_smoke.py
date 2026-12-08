"""Run with MURAL_ADMIN_TOKEN=test-browser-key on port 5004. Uses real login cookies."""
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    context=browser.new_context();page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    def public_api(route):
        url=route.request.url
        if url.endswith('/revision'):route.fulfill(json={'revision':'1'})
        elif '/api/ptp' in url:route.fulfill(json={'events':[],'next':None})
        elif url.endswith('/dashboard'):route.fulfill(json={'dashboard':None})
        else:route.fulfill(json={'posts':[]})
    def setup(ctx):
        ctx.route('**/api/mural**',public_api);ctx.route('**/api/ptp**',public_api)
    setup(context)
    page.goto('http://127.0.0.1:5004/')
    page.click('#settings-open');page.fill('#settings-token','test-browser-key');page.get_by_role('button',name='Aplicar em todos os menus').click();page.locator('#settings-access-status').filter(has_text='30 dias').wait_for()
    page.fill('#settings-actor','Leonardo');page.click('#settings-save-actor');page.click('#settings-close')
    assert page.evaluate('AppSettings.token()')==''
    assert page.evaluate("sessionStorage.getItem('man-rd-access-session')") is None
    assert 'man_rd_editor' not in page.evaluate('document.cookie')
    cookies=context.cookies();assert any(c['name']=='man_rd_editor' and c['httpOnly'] and c['expires']>0 for c in cookies)
    state=context.storage_state();context.close()
    # New session with only persistent cookies/localStorage: no sessionStorage.
    restored=browser.new_context(storage_state=state);setup(restored);page=restored.new_page();page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto('http://127.0.0.1:5004/cronograma-ptp');page.wait_for_function('AppSettings.hasAccess()')
    assert page.evaluate('AppSettings.actor()')=='Leonardo'
    assert page.evaluate('AppSettings.ptpAccessIssue()')==''
    assert (page.request.get('http://127.0.0.1:5004/api/settings/access')).json()=={'authorized':True}
    for path in ['/oficio-amma','/']:
        page.goto('http://127.0.0.1:5004'+path);page.wait_for_function('AppSettings.hasAccess()')
    other=restored.new_page();other.goto('http://127.0.0.1:5004/cronograma-ptp');other.wait_for_function('AppSettings.hasAccess()')
    page.click('#settings-open');page.click('#settings-forget');page.locator('#settings-access-status').filter(has_text='Modo de consulta').wait_for()
    other.wait_for_function('!AppSettings.hasAccess()')
    page.reload();page.wait_for_function('!AppSettings.hasAccess()');assert page.evaluate('AppSettings.actor()')==''
    assert (page.request.get('http://127.0.0.1:5004/api/settings/access')).json()=={'authorized':False}
    assert not errors,errors;browser.close()
print('Remembered access passed: real HttpOnly cookie, restart persistence, name, menus, shared tabs and logout.')
