"""Exercise real local WASM OCR and Flask parser, mocking only shared storage."""
import os
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get('TEST_BASE_URL', 'http://127.0.0.1:5011')
regions = ['GYN','MET','MOR','RIO','IPO','MBL','URU','ANA','FOR','LUZ','EQTL GO']
values = [(96.7,89.8,83.2,13.61),(100,90.7,84.4,15),(94.4,85.9,75.3,9.21),(98.4,89.5,76.1,13.44),(96.9,86.6,75.4,10.39),(95.6,86.7,70.7,9.54),(100,87.8,78,12.46),(99.9,84.6,74.9,10.27),(95.5,86.9,72.4,9.76),(99.6,88,68.8,11.38),(98,87.8,78.2,11.8)]
rows = [dict(zip(['completed','efficiency','adherence','efficacy'], value),region=region) for region,value in zip(regions,values)]
# A report-like chart with horizontal bars, regional labels and decimal commas.
picture = Image.new('RGB',(1390,608),'white')
draw = ImageDraw.Draw(picture)
font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',14)
heading = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',22)
draw.text((210,50),'Indicadores de desempenho',font=heading,fill='#102d4c')
for index,(region,numbers) in enumerate(zip(regions,values)):
    y=198+index*32
    draw.text((203,y),f'{index+1:02}.{region}' if index<10 else region,font=font,fill='#102d4c')
    for col,number in enumerate(numbers):
        x=277+col*278
        draw.rectangle((x,y+8,x+200,y+13),fill='#e4eaed')
        draw.rectangle((x,y+8,x+150,y+13),fill='#269f92')
        label=(f'{number:.1f}%' if col<3 else f'{number:.2f}').replace('.',',')
        draw.text((x+220,y),label,font=font,fill='#102d4c')
buffer=BytesIO();picture.save(buffer,format='PNG')
published=[]
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page()
    page.on('pageerror',lambda error:print('Browser error:',error,flush=True))
    page.on('console',lambda message:print('Browser:',message.text,flush=True) if message.type=='error' else None)
    external=[]
    page.on('request',lambda request:external.append(request.url) if not request.url.startswith((BASE,'data:','blob:')) else None)
    def route(r):
        if r.request.method=='POST':
            published.append(r.request.post_data_json)
            result={'ok':True}
        else:
            result={'dashboard':{'reference':'Print de teste','rows':rows} if published else None,'updated_at':'2026-12-09T12:00:00Z','image_url':'/api/mural/test/image' if published else None}
        r.fulfill(json=result)
    page.route('**/api/mural/dashboard',route)
    page.route('**/api/mural',lambda r:r.fulfill(json={'posts':[]}))
    page.request.post(BASE+'/api/settings/access',headers={'X-Mural-Token':'test-browser-key'})
    page.goto(BASE+'/')
    page.evaluate("() => {const originalRead=DashboardOCR.read;DashboardOCR.read=async(...args)=>{const text=await originalRead(...args);window.ocrText=text;return text;};}")
    page.get_by_text('Atualizar indicadores a partir de print',exact=True).click()
    page.locator('#dashboard-print').set_input_files({'name':'print.png','mimeType':'image/png','buffer':buffer.getvalue()})
    page.get_by_role('button',name='Ler indicadores do print').click()
    page.wait_for_function("document.getElementById('dashboard-feedback').textContent.includes('preservados') || !document.getElementById('dashboard-review').hidden",timeout=120000)
    print(page.locator('#dashboard-feedback').inner_text(),flush=True)
    assert not page.locator('#dashboard-review').is_hidden(),page.evaluate('window.ocrText')
    try:
        expect(page.locator('#dashboard-review')).to_be_visible(timeout=120000)
    except Exception:
        print(page.locator('#dashboard-feedback').inner_text())
        raise
    assert page.locator('#dashboard-editor input').count()==0
    assert page.locator('#dashboard-editor tr').count()==11
    for index,numbers in enumerate(values):
        cells=page.locator('#dashboard-editor tr').nth(index).locator('td').all_text_contents()
        expected=[(f'{n:.1f}%' if i<3 else f'{n:.2f}').replace('.',',') for i,n in enumerate(numbers)]
        assert cells==expected,(cells,expected)
    assert not published
    page.locator('#dashboard-publish').click()
    expect(page.locator('#dashboard-feedback')).to_contain_text('publicados para todos')
    assert set(published[0])=={'proof','image'}
    expect(page.locator('#dashboard-source-link')).to_be_visible()
    assert not external,external
    browser.close()
print('Real local OCR passed: 44 exact values, read-only review, signed publication, no external requests.')
