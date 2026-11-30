"""Calendar page. Scheduling data stays in the user's browser."""
from flask import Blueprint, render_template

ptp = Blueprint('ptp', __name__)


@ptp.get('/cronograma-ptp')
def calendar_page():
    return render_template('ptp.html')


@ptp.post('/api/ptp/spreadsheet')
def parse_spreadsheet():
    from flask import request, jsonify
    from spreadsheet import read_spreadsheet
    file = request.files.get('file')
    if not file or not file.filename:
        return jsonify(errors=['Selecione uma planilha XLSX ou CSV.']), 422
    try:
        result = read_spreadsheet(file.stream.read(4 * 1024 * 1024 + 1), file.filename, request.form.get('sheet') or None)
        return jsonify(result)
    except ValueError as exc:
        return jsonify(errors=[str(exc)]), 422
    except Exception:
        return jsonify(errors=['Não foi possível ler a planilha. Confira o arquivo e salve novamente como XLSX ou CSV.']), 422
