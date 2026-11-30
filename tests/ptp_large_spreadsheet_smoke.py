from io import BytesIO
import os
from openpyxl import Workbook
from openpyxl.drawing.image import Image as ExcelImage
from PIL import Image
from playwright.sync_api import sync_playwright

book=Workbook();sheet=book.active;sheet.title='Orçamento'
sheet.append(['EQUIPE','DATA DA PROGRAMAÇÃO','SE_AL','OSE'])
sheet.append(['RD 01','30/11/2026','ATL 20',6001551889])
# An embedded image reproduces large operational workbooks without excessive data rows.
picture=BytesIO();Image.frombytes('RGB',(1400,1400),os.urandom(1400*1400*3)).save(picture,'PNG');picture.seek(0)
sheet.add_image(ExcelImage(picture),'F1')
# Formatting below the table should not consume the data-row limit.
sheet.cell(20000,1).number_format='@'
raw=BytesIO();book.save(raw)
assert len(raw.getvalue())>4*1024*1024
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page();uploads=[];page.on('request',lambda req:uploads.append(req.url) if req.method=='POST' else None)
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.get_by_role('button',name='Importar planilha',exact=True).click()
    page.locator('#spreadsheet-file').set_input_files({'name':'large.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':raw.getvalue()})
    page.wait_for_function("document.getElementById('spreadsheet-message').textContent !== 'Lendo e conferindo a planilha…'", timeout=130000)
    assert '1 novos' in page.locator('#spreadsheet-message').inner_text(), page.locator('#spreadsheet-message').inner_text()
    page.get_by_role('button',name='Importar novos serviços').click()
    page.locator('#spreadsheet-message').filter(has_text='1 serviços importados.').wait_for()
    assert not uploads,uploads
    page.locator('#spreadsheet-file').set_input_files({'name':'data.csv','mimeType':'text/csv','buffer':'EQUIPE;DATA DA PROGRAMAÇÃO;SE_AL;OSE\nRD 02;01/12/2026;GOL 25;000123\n'.encode()})
    page.locator('#spreadsheet-message').filter(has_text='1 novos').wait_for()
    assert '000123' in page.locator('#spreadsheet-preview').inner_text()
    assert '01/12/2026' in page.locator('#spreadsheet-preview').inner_text()
    page.locator('#spreadsheet-file').set_input_files({'name':'bad.xlsx','mimeType':'application/octet-stream','buffer':b'not a zip'})
    page.wait_for_function("document.getElementById('spreadsheet-message').textContent !== 'Lendo e conferindo a planilha…'")
    assert page.locator('#spreadsheet-confirm').is_disabled()
    browser.close()
print('Large-file browser passed: XLSX >4 MB, embedded image, empty formatted rows, CSV leading zeros, invalid file, no uploads.')
