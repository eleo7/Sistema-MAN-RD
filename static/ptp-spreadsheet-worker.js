/* Parsing stays in a worker: the file is never uploaded. */
importScripts('vendor/exceljs.min.js', 'vendor/papaparse.min.js', 'vendor/fflate.min.js');
const normalize = value => String(value ?? '').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toUpperCase().replace(/[^A-Z0-9]+/g,' ').trim();
const aliases = {team:['EQUIPE','EQUIP','NOME DA EQUIPE'],day:['DATA DA PROGRAMACAO','DATA PROGRAMACAO','DATA'],substation:['SE AL','SE A','SE ALIMENTADOR'],ose:['OSE','OS E','NUMERO OSE']};
function valueOf(value) {
  if(value && typeof value==='object' && !(value instanceof Date)) {
    if('formula' in value || 'sharedFormula' in value)return value.result ?? null;
    if(value.richText)return value.richText.map(r=>r.text).join('');
    if('text' in value)return value.text;
    return null;
  }
  return value;
}
function text(value){value=valueOf(value);return value===null || value===undefined?'':String(value).trim();}
function dateText(raw, date1904) {
  let value=valueOf(raw);
  if(value instanceof Date && Number.isFinite(value.getTime()))return value.toISOString().slice(0,10);
  if(typeof value==='number'){
    value=new Date(Math.round((value-(date1904?24107:25569))*86400000));
    if(Number.isFinite(value.getTime()))return value.toISOString().slice(0,10);
  }
  const str=text(value);let match=/^(\d{2})[/-](\d{2})[/-](\d{4})$/.exec(str);
  const iso=match?`${match[3]}-${match[2]}-${match[1]}`:str;
  if(/^\d{4}-\d{2}-\d{2}$/.test(iso)){
    const d=new Date(iso+'T12:00:00Z');
    if(Number.isFinite(d.getTime()) && d.toISOString().slice(0,10)===iso)return iso;
  }
  throw new Error('Data da programação inválida (use DD/MM/AAAA).');
}
self.onmessage=async ({data:{file,sheet}})=>{
  try{
    if(file.size>25*1024*1024)throw new Error('A planilha deve ter no máximo 25 MB.');
    const buffer=await file.arrayBuffer();let rows,sheets,selected,date1904=false;
    if(file.name.toLowerCase().endsWith('.xlsx')){
      const book=new ExcelJS.Workbook();
      // Drawings are irrelevant to scheduling and some Excel producers use
      // drawing relationships unsupported by ExcelJS. Remove only drawing/media
      // parts and references, preserving cell contents, styles and date formats.
      // Structured-table metadata is also omitted; its data lives in worksheet cells.
      let total=0, entries=0;
      const files=fflate.unzipSync(new Uint8Array(buffer), {filter: info=>{
        if(++entries>10000)throw new Error('Planilha muito complexa. Salve somente a aba desejada como CSV.');
        if(/^xl\/(media|drawings|tables)\//.test(info.name))return false;
        total+=info.originalSize;
        if(total>128*1024*1024)throw new Error('A planilha descompactada é muito grande. Salve somente a aba desejada como CSV.');
        return true;
      }});
      for(const name of Object.keys(files)){
        if(/^xl\/(?:worksheets|tables)\/[^/]+\.xml$/.test(name)){
          const xml=fflate.strFromU8(files[name]).replace(/<(?:[\w]+:)?(?:drawing|legacyDrawing|legacyDrawingHF)\b[^>]*\/\s*>/g,'')
            // Excel's date grouping filters affect display, not cell values.
            // ExcelJS cannot parse dateGroupItem in table/worksheet filters.
            .replace(/<(?:[\w]+:)?autoFilter\b[^>]*>[\s\S]*?<\/(?:[\w]+:)?autoFilter\s*>/g,'')
            .replace(/<(?:[\w]+:)?autoFilter\b[^>]*\/\s*>/g,'')
            .replace(/<(?:[\w]+:)?tableParts\b[^>]*>[\s\S]*?<\/(?:[\w]+:)?tableParts\s*>/g,'');
          files[name]=fflate.strToU8(xml);
        }else if(name.endsWith('.rels')){
          const xml=fflate.strFromU8(files[name]).replace(/<Relationship\b[^>]*\/\s*>/g, tag=>/Type=["'][^"']*\/(?:drawing|vmlDrawing|image|table)["']/.test(tag)?'':tag);
          files[name]=fflate.strToU8(xml);
        }
      }
      await book.xlsx.load(fflate.zipSync(files,{level:1}));
      sheets=book.worksheets.map(s=>s.name);
      selected=sheet || sheets.find(s=>normalize(s)==='ORCAMENTO') || sheets[0];
      const ws=book.getWorksheet(selected);
      if(!ws)throw new Error('Aba da planilha não encontrada.');
      date1904=Boolean(book.properties.date1904);
      rows=[];
      // Formatted but empty rows do not count toward the data limit.
      ws.eachRow({includeEmpty:false},(row,number)=>{
        const values=row.values.slice(1);
        if(values.some(v=>text(v)!==''))rows.push({number,values});
        if(rows.length>10050)throw new Error('Use no máximo 10.000 linhas de dados por aba.');
      });
    }else if(file.name.toLowerCase().endsWith('.csv')){
      let csv=new TextDecoder('utf-8',{fatal:false}).decode(buffer);
      if(csv.includes('\uFFFD'))csv=new TextDecoder('windows-1252').decode(buffer);
      const result=Papa.parse(csv,{skipEmptyLines:'greedy',delimitersToGuess:[',',';','\t']});
      if(result.errors.some(e=>e.type==='Quotes'))throw new Error('CSV com aspas inválidas. Salve novamente o arquivo.');
      rows=result.data.map((values,index)=>({number:index+1,values}));
      if(rows.length>10050)throw new Error('Use no máximo 10.000 linhas de dados por aba.');
      selected='CSV';sheets=[selected];
    }else throw new Error('Use XLSX ou CSV. Salve arquivos XLS como XLSX.');
    let mapping=null,serviceColumn=-1,count=0;const records=[],errors=[];
    for(const {number,values} of rows){
      if(!mapping){
        const headers=values.map(normalize),candidate={};
        for(const [key,names] of Object.entries(aliases))candidate[key]=headers.findIndex(h=>names.includes(h));
        if(Object.values(candidate).every(i=>i>=0)){mapping=candidate;serviceColumn=headers.findIndex(h=>['TIPO DA DEMANDA','TIPO DE DEMANDA','TIPO DA DEMAND','SERVICO'].includes(h));}
        else if(++count>=50)break;
        continue;
      }
      if(records.length+errors.length>=10000)throw new Error('Use no máximo 10.000 linhas de dados por aba.');
      try{
        const record={};for(const [key,index] of Object.entries(mapping))record[key]=text(values[index]);
        if(['team','substation','ose'].some(k=>!record[k] || record[k].length>160))throw new Error('Preencha EQUIPE, SE_AL e OSE (até 160 caracteres).');
        record.day=dateText(values[mapping.day],date1904);
        Object.assign(record,{team_type:'Não informado',service:text(values[serviceColumn]).slice(0,3000)||'Serviço da OSE '+record.ose,priority:'media',review:'pendente',notes:'',row:number});
        records.push(record);
      }catch(error){errors.push({row:number,message:error.message});}
    }
    if(!mapping)errors.push({row:1,message:'Cabeçalhos não encontrados. Selecione a aba com EQUIPE, DATA DA PROGRAMAÇÃO, SE_AL e OSE.'});
    self.postMessage({sheet:selected,sheets,records,errors});
  }catch(error){self.postMessage({failure:error.message || 'Não foi possível ler a planilha. Salve novamente como XLSX ou CSV.'});}
};
