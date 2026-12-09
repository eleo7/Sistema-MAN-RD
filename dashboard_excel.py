"""Read BI's HTML measure from XLSX without rendering or executing HTML."""
import re
from html.parser import HTMLParser
from io import BytesIO
from zipfile import ZipFile, BadZipFile
from xml.etree.ElementTree import ParseError
from openpyxl import load_workbook

REGIONS = ['GYN', 'MET', 'MOR', 'RIO', 'IPO', 'MBL', 'URU', 'ANA', 'FOR', 'LUZ', 'EQTL GO']
FIELDS = ['completed', 'efficiency', 'adherence', 'efficacy']


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.ignored += 1

    def handle_endtag(self, tag):
        if tag in ('script', 'style') and self.ignored:
            self.ignored -= 1

    def handle_data(self, data):
        value = ' '.join(data.split())
        if value and not self.ignored:
            self.parts.append(value)


def parse_html(html):
    parser = TextOnly()
    parser.feed(html)
    parts = parser.parts
    titles = ['Circuitos Concluídos', 'Eficiência dos Circuitos Concluídos', 'Aderência da Execução', 'Eficácia do PMRD']
    positions = []
    for title in titles:
        matches = [i for i, value in enumerate(parts) if value.casefold() == title.casefold()]
        if len(matches) != 1:
            raise ValueError('O painel deve conter os quatro indicadores esperados, uma única vez.')
        positions.append(matches[0])
    if positions != sorted(positions):
        raise ValueError('A ordem dos indicadores no BI mudou. Importe o painel padrão.')
    found = {}
    for index, value in enumerate(parts):
        match = re.fullmatch(r'(?:\d{1,2}[.\s-]+)?(' + '|'.join(REGIONS) + ')', value.upper())
        if not match:
            continue
        region = match[1]
        if index <= positions[-1] or region in found:
            raise ValueError(f'{region}: regional repetida ou fora da tabela.')
        numbers = parts[index+1:index+5]
        if len(numbers) != 4:
            raise ValueError(f'{region}: indicadores incompletos.')
        clean = {'region': region}
        for column, (field, number) in enumerate(zip(FIELDS, numbers)):
            pattern = r'\d{1,3}(?:[,.]\d{1,2})?\s*%' if column < 3 else r'\d{1,3}(?:[,.]\d{1,2})?'
            if not re.fullmatch(pattern, number):
                raise ValueError(f'{region}: valor inválido em {field}. Exporte novamente o painel completo.')
            clean[field] = float(number.rstrip('%').strip().replace(',', '.'))
        found[region] = clean
    missing = [region for region in REGIONS if region not in found]
    if missing:
        raise ValueError('Faltam regionais ou consolidado no arquivo: ' + ', '.join(missing) + '.')
    return [found[region] for region in REGIONS]


def read_excel(raw):
    try:
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 1000 or sum(entry.file_size for entry in archive.infolist()) > 20000000:
                raise ValueError('Planilha muito grande após descompactação. Exporte somente o painel de indicadores.')
        workbook = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    except (BadZipFile, OSError, KeyError, TypeError, ParseError) as error:
        raise ValueError('Arquivo Excel inválido. Selecione a exportação .xlsx do BI.') from error
    try:
        if len(workbook.worksheets) > 20:
            raise ValueError('Exporte somente o painel de indicadores, com até 20 abas.')
        candidates = []
        cells = 0
        for sheet in workbook:
            # BI exports can incorrectly declare dimension A1 despite data in A4.
            sheet.reset_dimensions()
            for index, row in enumerate(sheet.iter_rows(values_only=True)):
                cells += len(row)
                if index >= 10000 or cells > 100000:
                    raise ValueError('Planilha muito extensa. Exporte somente o painel de indicadores.')
                for value in row:
                    if isinstance(value, str) and re.search(r'<(?:div|table)\b', value, re.I):
                        if len(value) > 1000000:
                            raise ValueError('Painel muito grande para importar.')
                        candidates.append((sheet.title, value))
        if len(candidates) != 1:
            raise ValueError('Selecione uma exportação com um único painel HTML de indicadores, como o modelo do BI.')
        sheet, html = candidates[0]
        return parse_html(html), sheet
    except (OSError, KeyError, TypeError, ParseError) as error:
        raise ValueError('Não foi possível ler a planilha. Exporte novamente o painel no BI.') from error
    finally:
        workbook.close()
