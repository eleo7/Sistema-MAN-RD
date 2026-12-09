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
