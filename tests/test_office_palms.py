from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree
import subprocess
import pytest
from PIL import Image
from app import app, PALMS, MODELS


def form(model):
    photo = BytesIO()
    Image.new('RGB', (50,50), 'green').save(photo, format='PNG')
    photo.seek(0)
    return {'model':model,'format':'zip','date':'2026-12-09','city':'Goiânia','signer':'Responsável','role':'Gerente',
            'point_id':'p1','location_p1':'Rua de teste','photo_p1':(photo,'photo.png')}


@pytest.mark.parametrize('model', list(PALMS)+['arvore'])
def test_selected_model_in_both_documents(model):
    response = app.test_client().post('/generate',data=form(model))
    assert response.status_code == 200
    with ZipFile(BytesIO(response.data)) as zipfile:
        pdf_text = subprocess.run(['pdftotext','-','-'],input=zipfile.read('oficio-amma.pdf'),capture_output=True,check=True).stdout.decode()
        with ZipFile(BytesIO(zipfile.read('oficio-amma.docx'))) as docx:
            root = ElementTree.fromstring(docx.read('word/document.xml'))
            word_text = ' '.join(root.itertext())
    excerpt = MODELS[model]
    assert excerpt in ' '.join(pdf_text.split())
    assert excerpt in ' '.join(word_text.split())


def test_options_and_invalid_selection():
    client = app.test_client()
    page = client.get('/oficio-amma').text
    for model in PALMS:
        assert f'value="{model}"' in page
    assert client.post('/generate',data=form('invalid')).status_code == 422


def test_new_signature_and_point_observations():
    data = form('palmeira')
    data.pop('signer')
    data.pop('role')
    data['observation_p1'] = 'Folhas secas & inclinação <acentuada>.'
    data['point_id'] = ['p1','p2']
    data['location_p2'] = 'Segunda localização'
    second = BytesIO()
    Image.new('RGB',(50,50),'green').save(second,format='PNG')
    second.seek(0)
    data['photo_p2'] = (second,'second.png')
    response = app.test_client().post('/generate',data=data)
    assert response.status_code == 200
    with ZipFile(BytesIO(response.data)) as archive:
        pdf = subprocess.run(['pdftotext','-','-'],input=archive.read('oficio-amma.pdf'),capture_output=True,check=True).stdout.decode()
        with ZipFile(BytesIO(archive.read('oficio-amma.docx'))) as word:
            doc = ' '.join(ElementTree.fromstring(word.read('word/document.xml')).itertext())
    for text in (pdf,doc):
        assert 'DANTON PABLO CORREIA NEVES' in text
        assert 'CRBio: 123117/04-D' in text
        assert 'BIÓLOGO' in text
        assert data['observation_p1'] in text
        assert text.count('Observação da vegetação:') == 1


def test_observation_length_validation():
    data = form('palmeira')
    data['observation_p1'] = 'x' * 2001
    response = app.test_client().post('/generate',data=data)
    assert response.status_code == 422
    assert any('observação da vegetação' in error for error in response.json['errors'])
