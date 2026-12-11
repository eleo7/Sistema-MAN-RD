from datetime import date, datetime
from io import BytesIO
from hashlib import sha256
from pathlib import Path
import re
import os
import warnings
from zipfile import ZipFile
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, render_template, request, send_file
from PIL import Image, ImageOps, UnidentifiedImageError
from werkzeug.exceptions import RequestEntityTooLarge

from documents import generate_docx, generate_pdf, PDF_FONT

ROOT = Path(__file__).parent
ASSET_VERSION = sha256(b''.join(p.read_bytes() for p in sorted((ROOT / 'static').iterdir()) if p.suffix in {'.js', '.css'})).hexdigest()[:12]
app = Flask(__name__)


@app.context_processor
def asset_version():
    return {'asset_version': ASSET_VERSION}

from ptp import ptp
app.register_blueprint(ptp)
from ptp_shared import shared_ptp
app.register_blueprint(shared_ptp)
from mural import mural
app.register_blueprint(mural)
from dashboard import dashboard
app.register_blueprint(dashboard)
app.config['MAX_CONTENT_LENGTH'] = 45 * 1024 * 1024
PALMS = {
    'palmeira': 'Palmeira Imperial',
    'palmeira_real': 'Palmeira Real',
    'areca_bambu': 'Palmeira Areca-bambu',
    'palmeira_leque': 'Palmeira Leque',
    'rafis': 'Palmeira Ráfis',
    'fenix': 'Palmeira Fênix',
    'jeriva': 'Palmeira Jerivá',
    'guariroba': 'Palmeira Guariroba',
    'buriti': 'Palmeira Buriti',
    'macauba': 'Palmeira Macaúba',
    'coqueiro': 'Coqueiro',
}
MODEL_LABELS = {**PALMS, 'arvore': 'Supressão de Árvore'}
MODELS = {key: 'supressão de ' + label for key, label in PALMS.items()}
MODELS['arvore'] = 'Supressão de Árvore: com risco de queda ou contato com rede elétrica de distribuição'
SIGNATURES = {
    'danton': {'signer': 'DANTON PABLO CORREIA NEVES', 'qualification': 'BIÓLOGO', 'registration': 'CRBio: 123117/04-D', 'role': 'BIÓLOGO'},
    'thiago': {'signer': 'THIAGO DUTRA SILVA', 'qualification': 'ENGENHEIRO AGRÔNOMO E TECNÓL. EM GEOPROCESSAMENTO', 'registration': 'CREA: Nº 17219/D-GO', 'role': 'COORDENADOR DE MEIO AMBIENTE E RESPONSÁVEL TÉCNICO'},
}
MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']


def clean_image(source, *, logo=False):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(source) as original:
                if original.format not in {'JPEG', 'PNG', 'WEBP'}:
                    raise ValueError('use uma imagem PNG, JPG ou WebP.')
                original.load()
                im = ImageOps.exif_transpose(original).convert('RGBA')
        if logo:
            bbox = im.getchannel('A').getbbox()
            if not bbox:
                raise ValueError('a imagem está totalmente transparente.')
            im = im.crop(bbox)
        im.thumbnail((1800, 1800))
        output = BytesIO()
        im.save(output, format='PNG')
        return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValueError('imagem inválida ou muito grande; use PNG, JPG ou WebP.') from None


def read_data():
    errors = []
    def field(name, label, default='', required=False, limit=250):
        value = request.form.get(name, default).strip()
        if required and not value:
            errors.append(f'{label}: preencha este campo.')
        if len(value) > limit:
            errors.append(f'{label}: use no máximo {limit} caracteres.')
        if any(ord(c) < 32 and c not in '\n\r\t' for c in value):
            errors.append(f'{label}: contém caracteres inválidos.')
        return value

    data = {
        'number': field('number', 'Número do ofício', limit=80),
        'city': field('city', 'Cidade', 'Goiânia', True, 100),
        'signer': field('signer', 'Signatário', SIGNATURES['danton']['signer'], True),
        'role': field('role', 'Cargo', SIGNATURES['danton']['role'], True),
        'qualification': field('qualification', 'Formação', SIGNATURES['danton']['qualification']),
        'registration': field('registration', 'Registro profissional', SIGNATURES['danton']['registration'], limit=100),
        'clients': field('clients', 'Clientes beneficiados', limit=12),
        'format': field('format', 'Formato', 'pdf'),
        'model': field('model', 'Modelo', 'palmeira'),
    }
    if data['model'] not in MODELS:
        errors.append('Selecione um modelo válido.')
    if data['format'] not in {'pdf', 'docx', 'zip'}:
        errors.append('Selecione um formato válido.')
    if data['clients'] and not re.fullmatch(r'[1-9][0-9]{0,8}', data['clients']):
        errors.append('Clientes beneficiados: informe um número inteiro positivo de até 9 dígitos.')
    try:
        parsed = date.fromisoformat(request.form.get('date', ''))
        data['date_text'] = f"{data['city']}, {parsed.day:02d} de {MONTHS[parsed.month - 1]} de {parsed.year}"
    except ValueError:
        errors.append('Data: informe uma data válida.')
    ids = request.form.getlist('point_id')
    if not 1 <= len(ids) <= 20 or len(set(ids)) != len(ids):
        errors.append('Adicione entre 1 e 20 pontos de evidência, sem duplicações.')
        ids = []
    data['points'] = []
    for index, pid in enumerate(ids, 1):
        if not re.fullmatch(r'[a-zA-Z0-9_-]{1,60}', pid):
            errors.append(f'Ponto {index}: identificador inválido.')
            continue
        location = field(f'location_{pid}', f'Ponto {index}: localização', required=True, limit=2000)
        uploads = [upload for upload in request.files.getlist(f'photo_{pid}') if upload.filename]
        photos = []
        if not uploads:
            errors.append(f'Ponto {index}: anexe a foto da evidência.')
        for photo_index, upload in enumerate(uploads, 1):
            try:
                photos.append(clean_image(upload.stream))
            except ValueError as exc:
                errors.append(f'Ponto {index}: foto {photo_index}: {exc}')
        data['points'].append({'location': location, 'photos': photos, 'observation': field(f'observation_{pid}', f'Ponto {index}: observação da vegetação', limit=2000)})
    upload = request.files.get('logo')
    local_logo = ROOT / 'assets' / 'logo.png'
    data['logo'] = None
    source = local_logo if local_logo.exists() else upload.stream if upload and upload.filename else None
    if source is None:
        errors.append('Logo: anexe o logo da Equatorial Energia para compor o cabeçalho.')
    else:
        try:
            data['logo'] = clean_image(source, logo=True)
        except ValueError as exc:
            errors.append(f'Logo: {exc}')
    if errors:
        return None, errors
    data['excerpt'] = MODELS[data['model']]
    return data, []


@app.get('/')
def home():
    return render_template('home.html')


@app.get('/oficio-amma')
def index():
    return render_template('index.html', signatures=SIGNATURES, model_labels=MODEL_LABELS, model_excerpts=MODELS, today=datetime.now(ZoneInfo('America/Sao_Paulo')).date().isoformat(), has_logo=(ROOT / 'assets' / 'logo.png').exists(), exact_font=PDF_FONT == 'TimesNewRoman')


@app.route('/api/settings/access', methods=['GET', 'POST', 'DELETE'])
def settings_access():
    from mural import authorized, key_authorized, editor_serializer, EDITOR_COOKIE, EDITOR_MAX_AGE
    secure = request.is_secure or bool(os.environ.get('VERCEL'))
    if request.method == 'GET':
        response = jsonify(authorized=authorized())
    elif request.method == 'DELETE':
        response = jsonify(ok=True)
        response.delete_cookie(EDITOR_COOKIE, path='/', secure=secure, httponly=True, samesite='Strict')
    elif key_authorized():
        response = jsonify(ok=True)
        response.set_cookie(EDITOR_COOKIE, editor_serializer().dumps('editor'), max_age=EDITOR_MAX_AGE,
                            secure=secure, httponly=True, samesite='Strict', path='/')
    else:
        response = jsonify(error='Chave inválida ou não configurada. Confira a chave de edição do mural.')
        response.status_code = 401
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.get('/health')
def health():
    return jsonify(status='ok')


@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return jsonify(errors=['Os anexos excedem 45 MB. Reduza o tamanho das fotos e tente novamente.']), 413


@app.post('/generate')
def generate():
    data, errors = read_data()
    if errors:
        return jsonify(errors=errors), 422
    output_format = data['format']
    if output_format == 'pdf':
        content, mime = generate_pdf(data), 'application/pdf'
    elif output_format == 'docx':
        content, mime = generate_docx(data), 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    else:
        buffer = BytesIO()
        with ZipFile(buffer, 'w') as archive:
            archive.writestr('oficio-amma.pdf', generate_pdf(data))
            archive.writestr('oficio-amma.docx', generate_docx(data))
        content, mime = buffer.getvalue(), 'application/zip'
    return send_file(BytesIO(content), mimetype=mime, as_attachment=True, download_name=f'oficio-amma.{output_format}', max_age=0)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
