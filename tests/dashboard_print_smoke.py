"""Browser upload/review flow; remote extraction and shared DB are mocked."""
import base64
import json
from io import BytesIO
from PIL import Image
from playwright.sync_api import sync_playwright, expect

image = BytesIO()
Image.new('RGB', (800, 500), 'white').save(image, format='PNG')
rows = [{'region': r, 'completed': 96.7, 'efficiency': 89.8, 'adherence': 83.2, 'efficacy': 13.61} for r in ['GYN','MET','MOR','RIO','IPO','MBL','URU','ANA','FOR','LUZ','EQTL GO']]
dashboard = {'reference': 'Print de teste', 'rows': rows}
published = []
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True, args=['--no-sandbox'])
    page = browser.new_page()
    def route(r):
        path = r.request.url.split('5011')[-1]
        if path == '/api/mural/dashboard/extract':
            result = {'dashboard': dashboard, 'proof': 'signed-test', 'image': 'data:image/png;base64,' + base64.b64encode(image.getvalue()).decode()}
        elif path == '/api/mural/dashboard':
            if r.request.method == 'POST':
                published.append(r.request.post_data_json)
                result = {'ok': True}
            else:
                result = {'dashboard': dashboard if published else None, 'updated_at': '2026-12-08T12:00:00Z', 'image_url': '/api/mural/test/image' if published else None}
        elif path == '/api/settings/access':
            result = {'authorized': True}
        else:
            result = {'posts': []}
        r.fulfill(json=result)
    page.route('**/api/**', route)
    page.goto('http://127.0.0.1:5011/')
    page.get_by_text('Atualizar indicadores a partir de print', exact=True).click()
    page.locator('#dashboard-print').set_input_files({'name': 'print.png', 'mimeType': 'image/png', 'buffer': image.getvalue()})
    page.get_by_role('button', name='Ler indicadores do print').click()
    expect(page.locator('#dashboard-review')).to_be_visible()
    assert page.locator('#dashboard-editor input').count() == 0
    assert page.locator('#dashboard-editor tr').count() == 11
    assert not published
    page.locator('#dashboard-publish').click()
    expect(page.locator('#dashboard-feedback')).to_contain_text('publicados para todos')
    assert set(published[0]) == {'proof', 'image'}
    expect(page.locator('#dashboard-source-link')).to_be_visible()
    browser.close()
print('Print dashboard: upload, read-only review, explicit publish and shared source link passed.')
