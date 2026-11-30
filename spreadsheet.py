"""Read spreadsheet rows in memory; never persist uploaded planning files."""
import csv
import re
import unicodedata
from datetime import date, datetime
from io import BytesIO, StringIO
from zipfile import ZipFile, BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel

ALIASES = {
 'team': {'EQUIPE', 'EQUIP', 'NOME DA EQUIPE'},
 'day': {'DATA DA PROGRAMACAO', 'DATA PROGRAMACAO', 'DATA'},
 'substation': {'SE AL', 'SE A', 'SE ALIMENTADOR'},
 'ose': {'OSE', 'OS E', 'NUMERO OSE'},
}


def normalized(value):
    text = unicodedata.normalize('NFKD', str(value or ''))
    text = ''.join(c for c in text if not unicodedata.combining(c))
    return re.sub(r'[^A-Z0-9]+', ' ', text.upper()).strip()


def identifier(value):
    if value is None or isinstance(value, bool):
        return ''
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def parse_date(value, epoch=None):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and not isinstance(value, bool) and epoch is not None:
        converted = from_excel(value, epoch)
        if isinstance(converted, datetime):
            return converted.date().isoformat()
    for fmt in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y'):
        try:
            return datetime.strptime(str(value).strip(), fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError('Data da programação inválida (use DD/MM/AAAA).')


def read_spreadsheet(content, filename, sheet=None):
    if len(content) > 4 * 1024 * 1024:
        raise ValueError('A planilha deve ter no máximo 4 MB.')
    book = None
    epoch = None
    if filename.lower().endswith('.xlsx'):
        try:
            with ZipFile(BytesIO(content)) as archive:
                if sum(info.file_size for info in archive.infolist()) > 30 * 1024 * 1024 or len(archive.infolist()) > 2000:
                    raise ValueError('Planilha muito grande após descompactar.')
            book = load_workbook(BytesIO(content), read_only=True, data_only=True, keep_links=False)
        except (BadZipFile, KeyError, OSError) as exc:
            raise ValueError('Arquivo XLSX inválido.') from exc
        sheets = book.sheetnames
        selected = sheet or next((s for s in sheets if normalized(s) == 'ORCAMENTO'), sheets[0])
        if selected not in sheets:
            book.close()
            raise ValueError('Aba da planilha não encontrada.')
        worksheet = book[selected]
        if (worksheet.max_column or 0) > 200 or (worksheet.max_row or 0) > 10050:
            book.close()
            raise ValueError('Use no máximo 200 colunas e 10.000 linhas de dados; remova formatação em linhas vazias excedentes.')
        rows = worksheet.iter_rows(values_only=True)
        epoch = book.epoch
    elif filename.lower().endswith('.csv'):
        try:
            text = content.decode('utf-8-sig')
        except UnicodeDecodeError:
            text = content.decode('cp1252')
        try:
            dialect = csv.Sniffer().sniff(text[:8192], delimiters=';,\t')
        except csv.Error:
            dialect = csv.excel
        rows = csv.reader(StringIO(text), dialect)
        sheets = [selected := 'CSV']
    else:
        raise ValueError('Use uma planilha .xlsx ou .csv. Salve arquivos .xls como .xlsx.')
    try:
        mapping = None
        records, errors = [], []
        for number, row in enumerate(rows, 1):
            if number > 10050:
                raise ValueError('A planilha ultrapassa o limite de 10.000 linhas de dados.')
            if mapping is None:
                headers = [normalized(v) for v in row]
                found = {key: next((i for i, h in enumerate(headers) if h in aliases), None) for key, aliases in ALIASES.items()}
                if all(i is not None for i in found.values()):
                    mapping = found
                    service_col = next((i for i, h in enumerate(headers) if h in ('TIPO DA DEMANDA','TIPO DE DEMANDA','TIPO DA DEMAND','SERVICO')), None)
                elif number >= 50:
                    break
                continue
            if not any(v is not None and str(v).strip() for v in row):
                continue
            def cell(index):
                return row[index] if index is not None and index < len(row) else None
            try:
                record = {key: identifier(cell(i)) for key, i in mapping.items()}
                if any(not record[k] for k in ('team','substation','ose')):
                    raise ValueError('Preencha EQUIPE, SE_AL e OSE.')
                if any(len(record[k]) > 160 for k in ('team','substation','ose')):
                    raise ValueError('Equipe, SE_AL ou OSE excede 160 caracteres.')
                record['day'] = parse_date(cell(mapping['day']), epoch)
                service = identifier(cell(service_col))
                record.update(team_type='Não informado', service=service[:3000] or 'Serviço da OSE ' + record['ose'], priority='media', review='pendente', notes='', row=number)
                records.append(record)
            except (ValueError, OverflowError) as exc:
                errors.append({'row': number, 'message': str(exc)})
        if mapping is None:
            message = 'Cabeçalhos não encontrados. Use EQUIPE, DATA DA PROGRAMAÇÃO, SE_AL e OSE nas primeiras 50 linhas.'
            if book:
                return {'sheet': selected, 'sheets': sheets, 'records': [], 'errors': [{'row': 1, 'message': message + ' Selecione outra aba.'}]}
            raise ValueError(message)
        return {'sheet': selected, 'sheets': sheets, 'records': records, 'errors': errors}
    finally:
        if book:
            book.close()
