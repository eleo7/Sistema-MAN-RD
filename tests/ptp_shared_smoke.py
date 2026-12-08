"""Browser integration with a simulated shared API; SQL is tested separately."""
import json
from urllib.parse import urlsplit, parse_qs
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    records={};errors=[];batches=[];authorized=False
    def route_api(route):
        global authorized
        req=route.request;path=urlsplit(req.url).path
        if path=='/api/settings/access':
            if req.method=='POST':authorized=req.headers.get('x-mural-token')=='editor'
            route.fulfill(json={'authorized':authorized,'ok':authorized});return
        if path.endswith('/revision'):route.fulfill(json={'revision':'1'});return
        if req.method=='GET':
            after=parse_qs(urlsplit(req.url).query).get('after',[''])[0]
            page=sorted((row for row in records.values() if row['id']>after),key=lambda row:row['id'])[:250]
            route.fulfill(json={'events':page,'next':page[-1]['id'] if len(page)==250 else None});return
        if not authorized:
            route.fulfill(status=401,json={'error':'Informe a chave de edição.'});return
        raw=req.post_data_json
        if path.endswith('/import'):
            batches.append(len(raw['records']));report={'inserted':0,'duplicates':0,'conflicts':[]}
            for row in raw['records']:
                existing=next((e for e in records.values() if e['ose']==row['ose']),None)
                if existing:
                    if all(existing[k]==row[k] for k in ['day','team','substation']):report['duplicates']+=1
                    else:report['conflicts'].append(row)
                else:
                    records[row['id']]={**row,'version':1};report['inserted']+=1
            route.fulfill(json=report);return
        if req.method=='PUT':
            old=records[path.rsplit('/',1)[1]]
            if old['version']!=raw['version']:
                route.fulfill(status=409,json={'error':'O serviço foi alterado por outro usuário.'});return
            saved={**raw,'version':old['version']+1};records[saved['id']]=saved;route.fulfill(json={'event':saved});return
        route.fulfill(status=500,json={'error':'Unexpected API call'})
    page=browser.new_page(viewport={'width':1440,'height':1000});page.on('pageerror',lambda e:errors.append(str(e)));page.route('**/api/**',route_api)
    page.goto('http://127.0.0.1:5001/cronograma-ptp')
    page.evaluate('''() => {
      const rows=Array.from({length:260},(_,i)=>({id:'local-'+String(i).padStart(4,'0'),version:3,day:today,team:'RD '+i,substation:'XAV 01',team_type:'Poda',service:'PODA MT/LV',priority:'media',review:'pendente',notes:'',ose:String(600000+i),execution:'programado'}));
      localStorage.setItem(STORAGE_KEY,JSON.stringify(rows));
    }''')
    page.reload();page.wait_for_function("document.querySelector('#total').textContent==='0'")
    assert 'Leonardo de Souza Neres' in page.locator('.creator').inner_text()
    assert page.locator('.avatar').count()==0 and page.locator('.sidebar-note').count()==0
    assert page.locator('.creator a').get_attribute('href')=='tel:+556296862434'
    page.click('#settings-open');page.on('dialog',lambda dialog:dialog.accept())
    page.click('#publish-local-ptp');page.locator('#sync-feedback').filter(has_text='Informe a chave').wait_for()
    assert page.evaluate('readRecords().length')==260
    page.evaluate("sessionStorage.setItem('man-rd-access-session','editor');sessionStorage.setItem('man-rd-actor','Leonardo')");page.reload();page.wait_for_function('AppSettings.hasAccess()');page.click('#settings-open');page.click('#publish-local-ptp');page.wait_for_function("document.querySelector('#total').textContent==='260'")
    assert batches==[100,100,60]
    assert page.evaluate('readRecords()[0].version')==3
    page.click('#publish-local-ptp');page.locator('#sync-feedback').filter(has_text='260 duplicados').wait_for();assert len(records)==260;page.click('#settings-close')
    other=browser.new_context().new_page();other.route('**/api/**',route_api);other.goto(page.url);other.wait_for_function("document.querySelector('#total').textContent==='260'")
    assert other.evaluate('localStorage.getItem("man-rd-ptp-v1")') is None
    page.locator('.calendar-service').first.click();page.click('#details-edit');page.fill('#service','Serviço atualizado')
    # Another user edits between opening and saving: reject stale save, preserve form.
    records['local-0000']['version']=2
    page.click('#save');page.locator('#form-message').filter(has_text='outro usuário').wait_for();assert page.locator('#service').input_value()=='Serviço atualizado'
    page.click('#close');page.click('#refresh');page.wait_for_function('allEvents[0]?.version===2')
    page.locator('.calendar-service').first.click();page.click('#details-edit');page.fill('#service','Serviço atualizado');page.click('#save');page.locator('#editor').wait_for(state='hidden')
    other.click('#refresh');other.wait_for_function("allEvents[0]?.service==='Serviço atualizado'")
    with page.expect_download() as download:page.click('#export')
    assert len(json.loads(open(download.value.path()).read()))==260
    page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not errors,errors;browser.close()
print('Shared PTP passed: token, local migration, batching, retry, pagination, second browser, conflict recovery, backup and sidebar.')
