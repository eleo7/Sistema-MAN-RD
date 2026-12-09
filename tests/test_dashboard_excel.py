from io import BytesIO
from zipfile import ZipFile
import re
from unittest.mock import patch
import pytest
from openpyxl import Workbook
from app import app
from dashboard import REGIONS
from dashboard_excel import read_excel


def workbook_html(missing=False):
    headings = '<div>Circuitos Concluídos</div><div>Eficiência dos Circuitos Concluídos</div><div>Aderência da Execução</div><div>Eficácia do PMRD</div>'
    return headings + ''.join('<div>' + region + '</div><div>100,0%</div><div>89,8%</div><div>87,9%</div><div>14,75</div>' for region in (REGIONS[:-1] if missing else REGIONS))


def fixture(html=None, duplicate=False):
    wb = Workbook()
    ws = wb.active
    ws['A1'] = 'Filtros aplicados: todas as regionais'
    ws['A3'] = 'HTML_Plano_Manutencao_2'
    ws['A4'] = html or workbook_html()
    if duplicate:
        ws['A5'] = ws['A4'].value
    out = BytesIO()
    wb.save(out)
    # Reproduce the real BI export's incorrect declared dimensions.
    modified = BytesIO()
    with ZipFile(BytesIO(out.getvalue())) as src, ZipFile(modified, 'w') as dest:
        for name in src.namelist():
            raw = src.read(name)
            if name == 'xl/worksheets/sheet1.xml':
                raw = re.sub(rb'<dimension ref="[^"]+"', b'<dimension ref="A1"', raw)
            dest.writestr(name, raw)
    return modified.getvalue()


def test_dimension_and_values():
    rows, sheet = read_excel(fixture())
    assert len(rows) == 11
    assert rows[0] == {'region':'GYN','completed':100,'efficiency':89.8,'adherence':87.9,'efficacy':14.75}
    assert rows[-1]['region'] == 'EQTL GO'


@pytest.mark.parametrize('raw', [b'not xlsx',fixture(workbook_html(True)),fixture(duplicate=True),fixture(workbook_html().replace('87,9%', '??')),fixture(workbook_html()+ '<div>GYN</div>')])
def test_invalid_exports(raw):
    with pytest.raises(ValueError):
        read_excel(raw)


def test_import_publish_shared_and_tampering(monkeypatch):
    monkeypatch.setenv('MURAL_ADMIN_TOKEN','edit')
    client = app.test_client()
    def upload():
        return {'file': (BytesIO(fixture()),'data (3).xlsx')}
    headers = {'X-Mural-Token':'edit'}
    with patch('dashboard.database') as db:
        assert client.post('/api/mural/dashboard/import-excel',data=upload()).status_code == 401
        response = client.post('/api/mural/dashboard/import-excel',data=upload(),headers=headers)
        assert response.status_code == 200
        db.assert_not_called()
        data = response.json
        assert data['source']['filename'] == 'data (3).xlsx'
        # A changed client-side row cannot override the signed server extraction.
        data['dashboard']['rows'][0]['completed'] = 1
        assert client.post('/api/mural/dashboard',json=data,headers=headers).status_code == 201
        import json
        stored = db.call_args.args[2]
        assert json.loads(stored['text'])['rows'][0]['completed'] == 100
        assert len(stored['text']) < 3000
        db.return_value = [{**stored,'created_at':'2026-12-09T12:00:00Z','has_image':False}]
        result = app.test_client().get('/api/mural/dashboard').json
        assert result['source']['filename'] == 'data (3).xlsx'
        assert len(result['dashboard']['rows']) == 11
        db.reset_mock()
        data['proof'] += 'bad'
        assert client.post('/api/mural/dashboard',json=data,headers=headers).status_code == 422
        db.assert_not_called()
