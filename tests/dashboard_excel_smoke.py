"""Use the real importer/server; mock only shared Supabase persistence."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_dashboard_excel import fixture

BASE = os.environ.get('TEST_BASE_URL','http://127.0.0.1:5013')
raw = Path(os.environ['BI_EXCEL_FILE']).read_bytes() if os.environ.get('BI_EXCEL_FILE') else fixture()
published=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page()
    captured=[]
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    def capture(response):
        if response.url.endswith('/api/mural/dashboard/import-excel') and response.status==200:
            captured.append(response.json())
    page.on('response',capture)
    def route(r):
        if r.request.method=='POST':
            published.append(r.request.post_data_json)
            r.fulfill(json={'ok':True})
        else:
            r.fulfill(json={'dashboard':captured[-1]['dashboard'] if published else None,'source':captured[-1]['source'] if published else None,'updated_at':'2026-12-09T12:00:00Z','image_url':None})
    page.route('**/api/mural/dashboard',route)
    page.route('**/api/mural',lambda r:r.fulfill(json={'posts':[]}))
    page.request.post(BASE+'/api/settings/access',headers={'X-Mural-Token':'test-browser-key'})
    page.goto(BASE+'/')
    page.get_by_text('Importar Excel do BI',exact=True).click()
    page.locator('#dashboard-file').set_input_files({'name':'data (3).xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':raw})
    page.get_by_role('button',name='Importar indicadores',exact=True).click()
    expect(page.locator('#dashboard-review')).to_be_visible()
    assert page.locator('#dashboard-editor input').count()==0
    assert page.locator('#dashboard-editor tr').count()==11
    expect(page.locator('#dashboard-import-source')).to_contain_text('data (3).xlsx')
    assert captured[0]['dashboard']['rows'][0]['completed']==100
    assert captured[0]['dashboard']['rows'][0]['efficacy']==14.75
    if os.environ.get('BI_EXCEL_FILE'):
        expected=[(100,89.8,87.9,14.75),(100,90.4,86.4,15),(94.6,86.1,76.8,9.51),(99.3,89.2,81,13.9),(97.2,86.4,79.4,10.79),(95.6,86.4,75.6,9.86),(100,87.9,81.7,12.71),(99.8,84.3,77.9,10.37),(94.9,87.2,85,10.51),(99.8,87.8,73,11.84),(98.8,87.8,82.2,12.2)]
        actual=[tuple(row[key] for key in ('completed','efficiency','adherence','efficacy')) for row in captured[0]['dashboard']['rows']]
        assert actual==expected,(actual,expected)
    assert not published
    page.locator('#dashboard-publish').click()
    expect(page.locator('#dashboard-feedback')).to_contain_text('publicados para todos')
    assert set(published[0])=={'proof','image'}
    expect(page.locator('#dashboard-source')).to_contain_text('data (3).xlsx')
    page.reload()
    expect(page.locator('#dashboard-source')).to_contain_text('data (3).xlsx')
    page.get_by_text('Importar Excel do BI',exact=True).click()
    page.locator('#dashboard-file').set_input_files({'name':'invalid.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':b'bad'})
    page.get_by_role('button',name='Importar indicadores',exact=True).click()
    expect(page.locator('#dashboard-feedback')).to_contain_text('preservados')
    expect(page.locator('#dashboard-review')).to_be_hidden()
    assert len(published)==1
    assert not errors, errors
    browser.close()
print('Excel BI: real import, 44 values, read-only review, source metadata, publication and invalid-file preservation passed.')
