"""Regression: Excel date-group filters in tables and worksheets must not block import."""
from datetime import datetime
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import re
from openpyxl import Workbook
from openpyxl.worksheet.table import Table
from playwright.sync_api import sync_playwright

book=Workbook();sheet=book.active;sheet.title='Orçamento'
sheet.append(['EQUIPE','DATA DA PROGRAMAÇÃO','SE_AL','OSE'])
sheet.append(['RD 01',datetime(2026,11,30),'ATL 20','00123'])
sheet.append(['RD 02',datetime(2026,12,1),'GOL 25','00124'])
sheet.add_table(Table(displayName='Programacao',ref='A1:D3'))
sheet.auto_filter.ref='A1:D3'
sheet.row_dimensions[2].hidden=True
raw=BytesIO();book.save(raw);modified=BytesIO()
filter_xml='<autoFilter ref="A1:D3"><filterColumn colId="1"><filters><dateGroupItem year="2026" month="12" dateTimeGrouping="month"/></filters></filterColumn></autoFilter>'
with ZipFile(raw) as source, ZipFile(modified,'w',ZIP_DEFLATED) as dest:
    for info in source.infolist():
        data=source.read(info.filename)
        if info.filename in ('xl/tables/table1.xml','xl/worksheets/sheet1.xml'):
            data=re.sub(rb'<autoFilter\b[^>]*/>',filter_xml.encode(),data)
            assert b'dateGroupItem' in data
        dest.writestr(info.filename,data)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page()
    page.goto('http://127.0.0.1:5000/cronograma-ptp')
    page.get_by_role('button',name='Importar planilha',exact=True).click()
    page.locator('#spreadsheet-file').set_input_files({'name':'filtered.xlsx','mimeType':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet','buffer':modified.getvalue()})
    page.wait_for_function("document.getElementById('spreadsheet-message').textContent !== 'Lendo e conferindo a planilha…'")
    assert '2 novos' in page.locator('#spreadsheet-message').inner_text(), page.locator('#spreadsheet-message').inner_text()
    rows=page.evaluate('spreadsheetResult.records')
    assert [(r['day'],r['ose']) for r in rows]==[('2026-11-30','00123'),('2026-12-01','00124')]
    page.locator('#spreadsheet-confirm').click()
    page.locator('#spreadsheet-message').filter(has_text='2 serviços importados.').wait_for()
    page.evaluate('readSpreadsheet()')
    assert '0 novos · 2 duplicados ignorados' in page.locator('#spreadsheet-message').inner_text()
    assert page.locator('#spreadsheet-confirm').is_disabled()
    browser.close()
print('Date-filter regression passed: table and worksheet filters, hidden rows, dates, leading zeros, repeated import.')
