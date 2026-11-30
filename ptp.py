"""PTP calendar: PostgreSQL in production, SQLite for local development."""
import os
import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, current_app, jsonify, render_template, request

ptp = Blueprint('ptp', __name__)
FIELDS = ('day', 'team', 'substation', 'team_type', 'service', 'priority', 'review', 'notes')
SCHEMA = '''CREATE TABLE IF NOT EXISTS ptp_events (
 id TEXT PRIMARY KEY, day TEXT NOT NULL, team TEXT NOT NULL, team_key TEXT NOT NULL,
 substation TEXT NOT NULL, team_type TEXT NOT NULL, service TEXT NOT NULL,
 priority TEXT NOT NULL, review TEXT NOT NULL, notes TEXT NOT NULL,
 version INTEGER NOT NULL DEFAULT 1, UNIQUE(day, team_key))'''


class StorageUnavailable(Exception):
    pass


@contextmanager
def database(write=False):
    url = current_app.config.get('PTP_DATABASE_URL') or os.environ.get('DATABASE_URL')
    if url:
        import psycopg
        from psycopg.rows import dict_row
        # TLS is required; use the Supabase session pooler connection string.
        db = psycopg.connect(url, sslmode='require', connect_timeout=10, row_factory=dict_row)
        def execute(sql, params=()):
            return db.execute(sql.replace('?', '%s'), params)
    else:
        if os.environ.get('VERCEL'):
            raise StorageUnavailable('Configure DATABASE_URL no Vercel com a conexão PostgreSQL do Supabase e faça um novo deploy.')
        path = current_app.config.get('PTP_SQLITE_PATH', str(Path(__file__).parent / '.runtime' / 'ptp.sqlite3'))
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(path, timeout=10)
        db.row_factory = sqlite3.Row
        execute = db.execute
    try:
        execute(SCHEMA)
        if url:
            execute('ALTER TABLE ptp_events ENABLE ROW LEVEL SECURITY')
        if write:
            if url:
                execute('LOCK TABLE ptp_events IN SHARE ROW EXCLUSIVE MODE')
            else:
                execute('BEGIN IMMEDIATE')
        yield execute
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def normalize(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def validate(raw):
    errors = []
    if not isinstance(raw, dict):
        return {}, ['Envie os dados do agendamento.']
    data = {}
    labels = dict(day='Data', team='Equipe', substation='Subestação', team_type='Tipo de equipe', service='Serviço', priority='Prioridade', review='Validação de coerência', notes='Observações')
    for field in FIELDS:
        value = raw.get(field, 'pendente' if field == 'review' else '')
        if not isinstance(value, str):
            errors.append(f'{labels[field]}: valor inválido.')
            value = ''
        value = value.strip()
        data[field] = value
        if not value and field != 'notes':
            errors.append(f'{labels[field]}: preencha este campo.')
        if len(value) > (3000 if field in ('service', 'notes') else 160):
            errors.append(f'{labels[field]}: texto muito longo.')
    try:
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', data['day']):
            raise ValueError
        date.fromisoformat(data['day'])
    except ValueError:
        errors.append('Data inválida.')
    if data['priority'] not in ('baixa', 'media', 'alta', 'urgente'):
        errors.append('Selecione uma prioridade válida.')
    if data['review'] not in ('pendente', 'coerente', 'revisar'):
        errors.append('Selecione uma validação de coerência válida.')
    if data['review'] == 'revisar' and not data['notes']:
        errors.append('Descreva nas observações o que precisa ser revisado.')
    data['team_key'] = normalize(data['team'])
    return data, errors


@ptp.errorhandler(StorageUnavailable)
def unavailable(exc):
    return jsonify(errors=[str(exc)]), 503


def storage_error():
    # Do not expose connection strings, credentials or database errors to clients.
    return jsonify(errors=['Não foi possível acessar o cronograma. Verifique a conexão com o banco e tente novamente.']), 503


@ptp.get('/cronograma-ptp')
def calendar_page():
    return render_template('ptp.html')


@ptp.get('/api/ptp')
def list_events():
    month = request.args.get('month', '')
    if not re.fullmatch(r'\d{4}-(0[1-9]|1[0-2])', month):
        return jsonify(errors=['Informe o mês no formato AAAA-MM.']), 400
    try:
        with database() as execute:
            rows = execute('SELECT * FROM ptp_events WHERE day LIKE ? ORDER BY day, team', (month + '-%',)).fetchall()
        return jsonify(events=[dict(r) for r in rows])
    except StorageUnavailable:
        raise
    except Exception:
        return storage_error()


@ptp.post('/api/ptp/validate')
@ptp.post('/api/ptp')
@ptp.put('/api/ptp/<event_id>')
def save_event(event_id=None):
    raw = request.get_json(silent=True)
    data, errors = validate(raw)
    if errors:
        return jsonify(errors=errors), 422
    checking = request.path.endswith('/validate')
    if checking:
        event_id = raw.get('id')
    try:
        with database(write=not checking) as execute:
            existing = None
            if event_id:
                existing = execute('SELECT * FROM ptp_events WHERE id = ?', (event_id,)).fetchone()
                if existing is None:
                    return jsonify(errors=['Agendamento não encontrado. Atualize o calendário.']), 404
                if not checking and raw.get('version') != existing['version']:
                    return jsonify(errors=['O agendamento foi alterado por outra pessoa. Atualize antes de editar.']), 409
            conflict = execute('SELECT id FROM ptp_events WHERE day = ? AND team_key = ? AND id <> ?', (data['day'], data['team_key'], event_id or '')).fetchone()
            if conflict:
                return jsonify(errors=['Conflito: esta equipe já tem um serviço programado neste dia. Edite o agendamento existente ou escolha outra data.']), 409
            if checking:
                return jsonify(message='Campos completos e nenhuma duplicidade de equipe neste dia. A conferência técnica deve ser registrada no campo de coerência.')
            identity = event_id or str(uuid4())
            version = existing['version'] + 1 if existing else 1
            if existing:
                execute('UPDATE ptp_events SET ' + ', '.join(f'{f} = ?' for f in (*FIELDS, 'team_key', 'version')) + ' WHERE id = ?', tuple(data[f] for f in FIELDS) + (data['team_key'], version, identity))
            else:
                execute('INSERT INTO ptp_events (' + ','.join((*FIELDS, 'team_key', 'version', 'id')) + ') VALUES (' + ','.join('?' for _ in range(11)) + ')', tuple(data[f] for f in FIELDS) + (data['team_key'], version, identity))
        return jsonify(event=dict(data, id=identity, version=version)), 200 if existing else 201
    except StorageUnavailable:
        raise
    except Exception:
        return storage_error()


@ptp.delete('/api/ptp/<event_id>')
def delete_event(event_id):
    raw = request.get_json(silent=True) or {}
    if not isinstance(raw, dict):
        return jsonify(errors=['Dados inválidos.']), 400
    try:
        with database(write=True) as execute:
            result = execute('DELETE FROM ptp_events WHERE id = ? AND version = ?', (event_id, raw.get('version', -1)))
            if result.rowcount != 1:
                return jsonify(errors=['O agendamento mudou ou foi removido. Atualize o calendário.']), 409
        return '', 204
    except StorageUnavailable:
        raise
    except Exception:
        return storage_error()
