from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
now=datetime.now(ZoneInfo('America/Sao_Paulo'));day=now.date().isoformat();old=(now.date()-timedelta(days=1)).isoformat()
base=dict(day=day,team='RD A',substation='XAV 01',team_type='Poda',service='PODA',priority='media',review='pendente',notes='',execution='programado')
rows=[dict(base,id='a',version=1,ose='1'),dict(base,id='b',version=1,ose='2',substation='MPO 02'),dict(base,id='c',version=1,ose='3',day=old,team='RD B')]
trash=[dict(base,id='deleted',version=2,ose='4',deleted_at='2026-12-08T12:00:00Z')]
revision=1;reads=0;restored=[]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.clock.install()
    def api(route):
        global revision,reads,trash
        req=route.request;path=urlsplit(req.url).path
        if path=='/api/settings/access':route.fulfill(json={'authorized':True,'ok':True});return
        if path.endswith('/revision'):route.fulfill(json={'revision':str(revision)});return
        if path=='/api/ptp':reads+=1;route.fulfill(json={'events':rows,'next':None});return
        if path.endswith('/trash'):route.fulfill(json={'events':trash,'next':None});return
        if path.endswith('/restore'):
            assert req.headers.get('x-ptp-actor')=='Leonardo'
            restored.append(req.post_data_json);revision+=1
            if '/deleted/' in path:
                rows.append({k:v for k,v in {**trash[0],'version':3}.items() if k!='deleted_at'});trash=[]
            route.fulfill(json={'ok':True});return
        if path.endswith('/history'):
            item={'id':1,'event_id':'a','version':1,'action':'created','actor':'Leonardo','data':rows[0],'created_at':'2026-12-08T12:00:00Z','deleted_at':None}
            route.fulfill(json={'history':[item],'current_version':2,'next':None});return
        route.fulfill(status=404,json={'error':path})
    page.route('**/api/**',api);page.goto('http://127.0.0.1:5002/cronograma-ptp');page.wait_for_function('allEvents.length===3')
    page.evaluate("sessionStorage.setItem('man-rd-actor','Leonardo');sessionStorage.setItem('man-rd-access-session','editor')");page.reload();page.wait_for_function('allEvents.length===3')
    # The previous day may belong to a different month; summary follows visible period.
    assert page.locator('#ptp-alert-summary').inner_text().endswith('Possíveis conflitos')
    assert page.locator('.calendar-service .ptp-alert-badge').filter(has_text='Possível conflito').count()==2
    if old[:7]==day[:7]:assert page.locator('.calendar-service .ptp-alert-badge').filter(has_text='Atrasado').count()==1
    original_reads=reads;page.clock.run_for(15050);assert reads==original_reads
    rows[0]['service']='PODA atualizada por outro usuário';revision+=1
    page.clock.run_for(15050);page.wait_for_function("allEvents[0].service.includes('outro usuário')")
    page.click('#new');page.fill('#team','Rascunho preservado');original_reads=reads;revision+=1;page.clock.run_for(15050);assert reads==original_reads;assert page.locator('#team').input_value()=='Rascunho preservado';page.click('#close');page.clock.run_for(15050);page.wait_for_function('lastRevision===\"3\"')
    page.locator('.calendar-service').first.click();page.click('#details-history');page.locator('.activity-entry').wait_for();assert 'Leonardo' in page.locator('#activity-list').inner_text();page.on('dialog',lambda dialog:dialog.accept());page.get_by_role('button',name='Restaurar esta versão').click();page.locator('#activity-message').filter(has_text='Serviço restaurado').wait_for();assert restored[0]=={'version':2,'history_id':1}
    page.click('#activity-trash');page.get_by_role('button',name='Restaurar serviço',exact=True).wait_for();page.get_by_role('button',name='Restaurar serviço',exact=True).click();page.locator('#activity-message').filter(has_text='Serviço restaurado').wait_for();assert len(rows)==4 and not trash
    page.click('#activity-close');page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth');assert not errors,errors;browser.close()
print('Activity passed: lightweight polling, automatic updates, draft preservation, alerts, history author, version restoration, trash and mobile.')
