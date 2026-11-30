from datetime import datetime
from io import BytesIO
from openpyxl import Workbook
from app import app


def xlsx():
    book=Workbook();book.active.title='AGENDA'
    sheet=book.create_sheet('Orçamento')
    sheet.append(['CONTROLLER','EQUIPE','DATA DA PROGRAMAÇÃO','SE_AL','OSE','TIPO DA DEMANDA'])
    sheet.append(['Pessoa','GOOT003M',datetime(2026,11,30),'ATL 20',6001551889,'PODA BT/TAT'])
    sheet.append(['Pessoa','GOOT003M','30/11/2026','ATL 20',6001555308,'PODA BT/TAT'])
    sheet.append(['Pessoa','GOOT003M','31/02/2026','ATL 20',6001555310,'PODA'])
    buffer=BytesIO();book.save(buffer);return buffer.getvalue()


def test_xlsx_mapping():
    response=app.test_client().post('/api/ptp/spreadsheet',data={'file':(BytesIO(xlsx()),'agenda.xlsx')})
    assert response.status_code==200
    data=response.json
    assert data['sheet']=='Orçamento'
    assert len(data['records'])==2
    first=data['records'][0]
    assert (first['team'],first['day'],first['substation'],first['ose'])==('GOOT003M','2026-11-30','ATL 20','6001551889')
    assert first['service']=='PODA BT/TAT'
    assert data['errors'][0]['row']==4


def test_csv_and_leading_zeros():
    data='EQUIPE;DATA DA PROGRAMACAO;SE_AL;OSE\nRD 01;05/12/2026;GOL 25;000123\n'
    r=app.test_client().post('/api/ptp/spreadsheet',data={'file':(BytesIO(data.encode()),'agenda.csv')})
    assert r.status_code==200
    assert r.json['records'][0]['ose']=='000123'
    assert r.json['records'][0]['day']=='2026-12-05'


def test_missing_headers_and_invalid_files():
    client=app.test_client()
    for content,name in [(b'abc','test.xlsx'),(b'EQUIPE,OSE\nRD 01,123','test.csv'),(b'abc','test.xls')]:
        assert client.post('/api/ptp/spreadsheet',data={'file':(BytesIO(content),name)}).status_code==422
    assert client.post('/api/ptp/spreadsheet').status_code==422
    assert client.post('/api/ptp/spreadsheet',data={'file':(BytesIO(xlsx()),'test.xlsx'),'sheet':'missing'}).status_code==422


def test_numeric_excel_date():
    book=Workbook();s=book.active;s.append(['EQUIPE','DATA DA PROGRAMAÇÃO','SE_AL','OSE']);s.append(['RD',46356,'GOL 25',123])
    buffer=BytesIO();book.save(buffer)
    r=app.test_client().post('/api/ptp/spreadsheet',data={'file':(BytesIO(buffer.getvalue()),'test.xlsx')})
    assert r.status_code==200
    assert r.json['records'][0]['day']=='2026-11-30'


def test_switch_to_another_sheet_without_headers():
    client=app.test_client()
    r=client.post('/api/ptp/spreadsheet',data={'file':(BytesIO(xlsx()),'test.xlsx'),'sheet':'AGENDA'})
    assert r.status_code==200
    assert r.json['records']==[]
    assert 'Orçamento' in r.json['sheets']
    assert 'Selecione outra aba' in r.json['errors'][0]['message']
