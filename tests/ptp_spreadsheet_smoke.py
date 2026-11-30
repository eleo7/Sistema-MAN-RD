from io import BytesIO
from openpyxl import Workbook
from playwright.sync_api import sync_playwright

book=Workbook();sheet=book.active;sheet.title='Orçamento'
sheet.append(['EQUIPE','DATA DA PROGRAMAÇÃO','SE_AL','OSE'])
sheet.append(['GOOT003M','30/11/2026','ATL 20',6001551889])
sheet.append(['GOOT003M','30/11/2026','ATL 20',6001555308])
sheet.append(['GOOT003M','30/11/2026','ATL 20',6001551889])
sheet.append(['Outra equipe','01/12/2026','GOL 25',6001551889])
sheet.append(['GOOT003M','31/02/2026','ATL 20',6001555310])
book.create_sheet('Agenda').append(['Sem dados'])
buffer=BytesIO();book.save(buffer)
file={'name':'agenda.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':buffer.getvalue()}
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1400,'height':1000},locale='pt-BR')
    errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.get_by_role('button',name='Importar planilha',exact=True).click()
    page.locator('#spreadsheet-file').set_input_files(file)
    page.locator('#spreadsheet-message').filter(has_text='2 novos · 1 duplicados ignorados · 1 OSEs com divergências · 1 linhas inválidas').wait_for()
    page.get_by_role('button',name='Importar novos serviços',exact=True).click()
    page.locator('#spreadsheet-message').filter(has_text='2 serviços importados.').wait_for()
    assert page.locator('#spreadsheet-confirm').is_disabled()
    page.locator('#spreadsheet-file').set_input_files(file)
    page.locator('#spreadsheet-message').filter(has_text='0 novos').wait_for()
    page.locator('#spreadsheet-close').click()
    assert page.locator('.day-event').count()==2
    assert 'OSE 6001551889' in page.locator('#day-events').inner_text()
    page.reload()
    page.get_by_role('button',name='30/11/2026, 2 serviços',exact=True).click()
    assert page.locator('.day-event').count()==2
    page.locator('.day-event').first.get_by_role('button',name='Editar').click()
    assert page.locator('#ose').input_value()=='6001551889'
    page.get_by_role('button',name='Salvar serviço',exact=True).click()
    page.locator('#editor').wait_for(state='hidden')
    assert page.locator('.day-event').count()==2
    assert not errors,errors
    browser.close()
print('Spreadsheet browser passed: preview, mapping, repeated OSE, divergences, invalid dates, distinct OSEs same team/day, repeated import, persistence and edit.')
