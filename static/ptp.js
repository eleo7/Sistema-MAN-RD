const $ = (id) => document.getElementById(id);
const priorityLabels = {baixa:'Baixa', media:'Média', alta:'Alta', urgente:'Urgente'};
const executionLabels={programado:'Programado',em_execucao:'Em execução',concluido:'Concluído',cancelado:'Cancelado'};
const reviewLabels = {pendente:'Pendente de conferência', coerente:'Ok', revisar:'Incoerente', improcedente:'Improcedente'};
const today = new Intl.DateTimeFormat('en-CA', {timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
let selected = today, month = today.slice(0,7), events = [], allEvents = [], editing = null, generation = 0, loaded = false;
const form = $('ptp-form');
function node(tag, text, cls) {const el=document.createElement(tag); if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function message(id, text, success=false){const el=$(id);el.textContent=text;el.hidden=!text;el.classList.toggle('success',success);}
const STORAGE_KEY = 'man-rd-ptp-v1';
const fields = ['day','team','substation','team_type','service','priority','review','notes','ose','execution'];
const recordKey = e => e.ose ? 'ose:'+teamKey(e.ose) : 'team:'+e.day+'|'+teamKey(e.team);
const teamKey = value => value.normalize('NFKC').toLocaleLowerCase('pt-BR').trim().replace(/\s+/g,' ');
function validateEvent(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('Agendamento inválido.');
  const result = {};
  raw = {...raw, ose: raw.ose ?? '', execution: raw.execution ?? 'programado'};
  for (const field of fields) {
    if(typeof raw[field] !== 'string') throw new Error('Campos do agendamento inválidos.');
    const value=raw[field].trim();
    if((!value && !['notes','ose'].includes(field)) || value.length>(['service','notes'].includes(field)?3000:160)) throw new Error('Preencha os campos obrigatórios e confira o tamanho dos textos.');
    result[field]=value;
  }
  const date = new Date(result.day+'T12:00:00Z');
  if(!/^\d{4}-\d{2}-\d{2}$/.test(result.day) || !Number.isFinite(date.getTime()) || date.toISOString().slice(0,10)!==result.day) throw new Error('Data inválida.');
  if(!Object.hasOwn(priorityLabels,result.priority) || !Object.hasOwn(reviewLabels,result.review)) throw new Error('Prioridade ou conferência inválida.');
  if(!Object.hasOwn(executionLabels,result.execution))throw new Error('Situação de execução inválida.');
  if(raw.id!==undefined) {
    if(typeof raw.id!=='string' || !/^[a-zA-Z0-9-]{1,80}$/.test(raw.id) || !Number.isSafeInteger(raw.version) || raw.version<1) throw new Error('Identificação do agendamento inválida.');
    result.id=raw.id;result.version=raw.version;
  }
  return result;
}
function checkedRecords(records) {
  if(!Array.isArray(records) || records.length>10000) throw new Error('Arquivo de cronograma inválido ou muito grande.');
  const ids=new Set(), teams=new Set();
  return records.map(raw=>{
    const e=validateEvent(raw), key=recordKey(e);
    if(!e.id || ids.has(e.id) || teams.has(key)) throw new Error('O cronograma contém identificadores repetidos ou OSE repetida ou conflito de equipe sem OSE no mesmo dia.');
    ids.add(e.id);teams.add(key);return e;
  });
}
function readRecords() {
  let text;
  try {text=localStorage.getItem(STORAGE_KEY);} catch {throw new Error('O navegador bloqueou o armazenamento. Libere os dados deste site para usar o cronograma.');}
  if(text===null)return [];
  try {return checkedRecords(JSON.parse(text));} catch {throw new Error('Não foi possível ler os dados locais. Eles foram preservados; exporte uma cópia antes de corrigir o armazenamento.');}
}
function writeRecords(records) {
  const checked=checkedRecords(records);
  try {localStorage.setItem(STORAGE_KEY,JSON.stringify(checked));} catch {throw new Error('Não foi possível salvar neste navegador. Verifique o espaço e a permissão de armazenamento. O formulário foi preservado.');}
}
async function withStorageLock(action) {
  return navigator.locks ? navigator.locks.request(STORAGE_KEY,action) : action();
}
async function api(url, options={}) {
  return withStorageLock(()=>{
    const records=readRecords();
    if(!options.method)return {allEvents:records,events:records.filter(e=>e.day.startsWith(new URL(url,location.origin).searchParams.get('month')+'-')).sort((a,b)=>a.day.localeCompare(b.day)||a.team.localeCompare(b.team))};
    const raw=JSON.parse(options.body), id=url.split('/').pop(), current=records.find(e=>e.id===id);
    if(options.method==='DELETE') {
      if(!current || raw.version!==current.version)throw new Error('O agendamento mudou ou foi removido. Atualize o calendário.');
      writeRecords(records.filter(e=>e.id!==id));return null;
    }
    const data=validateEvent(raw), checking=id==='validate';
    if(options.method==='PUT' && (!current || current.version!==raw.version))throw new Error('O agendamento foi alterado em outra aba. Atualize antes de editar.');
    if(records.some(e=>recordKey(e)===recordKey(data) && e.id!==(checking?data.id:current?.id)))throw new Error('Conflito: esta OSE já foi cadastrada, ou a equipe já possui um serviço sem OSE neste dia.');
    if(checking)return {message:'Campos completos e nenhuma duplicidade de OSE ou de equipe sem OSE neste dia. A conferência técnica deve ser registrada no campo de coerência.'};
    const saved={...data,id:current?.id||crypto.randomUUID(),version:current?current.version+1:1};
    writeRecords([...records.filter(e=>e.id!==saved.id),saved]);return {event:saved};
  });
}
let viewMode='calendar', agendaPage=1;
const dayScrollPositions=new Map();
const filterIds=['filter-search','filter-team','filter-se','filter-substation','filter-priority','filter-review','filter-execution'];
const searchKey=value=>teamKey(value).normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const seCode=value=>String(value || '').trim().slice(0,3).toUpperCase();
function serviceCategory(service){
  const description=searchKey(service || '');
  const poda=/\bpoda\b/.test(description), degradacao=/\bdegradacao\b/.test(description);
  if(poda && degradacao)return {key:'misto',label:'PODA + DEGRADAÇÃO'};
  if(poda)return {key:'poda',label:'PODA'};
  if(degradacao)return {key:'degradacao',label:'DEGRADAÇÃO'};
  return {key:'outros',label:'OUTROS SERVIÇOS'};
}
function weekDates(){
  const first=new Date(selected+'T12:00:00Z');first.setUTCDate(first.getUTCDate()-((first.getUTCDay()+6)%7));
  return Array.from({length:7},(_,i)=>{const d=new Date(first);d.setUTCDate(d.getUTCDate()+i);return d.toISOString().slice(0,10);});
}
function activeEvents(){if(viewMode!=='week')return events;const days=weekDates();return allEvents.filter(e=>e.day>=days[0]&&e.day<=days[6]);}
function filteredEvents(source=activeEvents()){
  const query=searchKey($('filter-search').value);
  return source.filter(e=>(!query || searchKey([e.team,e.ose,e.substation,e.service,e.team_type,e.notes].join(' ')).includes(query)) &&
    (!$('filter-team').value || e.team===$('filter-team').value) &&
    (!$('filter-se').value || seCode(e.substation)===$('filter-se').value) &&
    (!$('filter-substation').value || e.substation===$('filter-substation').value) &&
    (!$('filter-priority').value || e.priority===$('filter-priority').value) &&
    (!$('filter-review').value || e.review===$('filter-review').value) && (!$('filter-execution').value || e.execution===$('filter-execution').value));
}
function refreshFilterOptions(){
  for(const [id,field,label] of [['filter-team','team','Todas as equipes'],['filter-se','substation','Todas as SEs'],['filter-substation','substation','Todas as localidades']]){
    const select=$(id), chosen=select.value, values=[...new Set(activeEvents().map(e=>id==='filter-se'?seCode(e[field]):e[field]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'pt-BR'));
    if(chosen && !values.includes(chosen))values.push(chosen);
    select.replaceChildren();const all=node('option',label);all.value='';select.append(all);
    for(const value of values){const option=node('option',value);option.value=value;select.append(option);}select.value=chosen;
  }
}
function sortedResults(){
  const order=$('agenda-sort').value, priorities={urgente:0,alta:1,media:2,baixa:3};
  return [...filteredEvents()].sort((a,b)=>(order==='priority'?priorities[a.priority]-priorities[b.priority]:order==='team'?a.team.localeCompare(b.team,'pt-BR'):0)||a.day.localeCompare(b.day)||a.team.localeCompare(b.team,'pt-BR')||(a.ose||'').localeCompare(b.ose||''));
}
function renderAgenda(){
  const results=sortedResults(), pages=Math.max(1,Math.ceil(results.length/50));agendaPage=Math.min(agendaPage,pages);
  const body=$('agenda-body');body.replaceChildren();
  for(const e of results.slice((agendaPage-1)*50,agendaPage*50)){
    const row=node('tr'),team=node('td'),service=node('td'),actions=node('td');
    team.append(node('strong',e.team),node('small',e.ose?'OSE '+e.ose:'Sem OSE'));
    service.append(node('strong',e.substation),node('small',e.service));
    const view=node('button','Visualizar','ptp-button'),edit=node('button','Editar','ptp-button');view.onclick=()=>openDetails(e.id);edit.onclick=()=>openEditor(e);actions.append(view,edit);
    row.append(node('td',e.day.split('-').reverse().join('/')),team,service,node('td',priorityLabels[e.priority]),node('td',reviewLabels[e.review]),node('td',executionLabels[e.execution]),actions);body.append(row);
  }
  if(!results.length){const row=node('tr'),cell=node('td',loaded?'Nenhum serviço encontrado. Ajuste os filtros ou selecione outro mês.':'Carregando programação…','empty-state');cell.colSpan=7;row.append(cell);body.append(row);}
  $('agenda-count').textContent=`${results.length} serviços encontrados`;$('agenda-page').textContent=`Página ${agendaPage} de ${pages}`;
  $('agenda-previous').disabled=agendaPage===1;$('agenda-next').disabled=agendaPage===pages;
}
function renderWeek(){
  const days=weekDates(), visible=filteredEvents(), table=$('week-table');table.replaceChildren();
  const header=node('tr');header.append(node('th','Equipe'));
  for(const day of days){const cell=node('th');cell.append(node('strong',new Intl.DateTimeFormat('pt-BR',{weekday:'short',timeZone:'UTC'}).format(new Date(day+'T12:00:00Z'))),node('small',day.split('-').reverse().join('/')));header.append(cell);}
  const head=node('thead');head.append(header);table.append(head);const body=node('tbody');
  const roster=filteredEvents(allEvents.filter(e=>e.day.startsWith(month+'-')||(e.day>=days[0]&&e.day<=days[6])));
  const teams=new Map(roster.map(e=>[teamKey(e.team),e.team]));
  for(const [key,name] of [...teams.entries()].sort((a,b)=>a[1].localeCompare(b[1],'pt-BR'))){
    const row=node('tr'),label=node('th',name);label.scope='row';row.append(label);
    for(const day of days){const cell=node('td'),items=visible.filter(e=>teamKey(e.team)===key&&e.day===day);
      if(!items.length)cell.append(node('span','Sem serviços','week-empty'));
      for(const e of items){const button=node('button',undefined,'week-service '+e.execution);button.type='button';button.setAttribute('aria-label',`Visualizar ${e.team}, OSE ${e.ose||'não informada'}, ${day}`);button.append(node('strong',e.substation),node('span',e.service),node('small',e.ose?'OSE '+e.ose:'Sem OSE'),node('span',executionLabels[e.execution],'execution-badge '+e.execution));button.onclick=()=>openDetails(e.id);cell.append(button);}
      row.append(cell);
    }body.append(row);
  }
  if(!teams.size){const row=node('tr'),cell=node('td','Nenhuma equipe encontrada no período com os filtros atuais.','empty-state');cell.colSpan=8;row.append(cell);body.append(row);}table.append(body);
  $('week-date').value=selected;$('week-range').textContent=`${days[0].split('-').reverse().join('/')} a ${days[6].split('-').reverse().join('/')}`;
}
function setView(mode){viewMode=mode;$('calendar-view').hidden=mode!=='calendar';$('agenda-view').hidden=mode!=='list';$('week-view').hidden=mode!=='week';$('day-section').hidden=mode!=='calendar';for(const name of ['calendar','list','week'])$('view-'+name).setAttribute('aria-pressed',String(mode===name));render();}
$('view-week').onclick=()=>setView('week');
$('week-date').onchange=()=>{if($('week-date').value){selected=$('week-date').value;month=selected.slice(0,7);load();}};
for(const id of filterIds)$(id).addEventListener(id==='filter-search'?'input':'change',()=>{agendaPage=1;render();});
$('clear-filters').onclick=()=>{for(const id of filterIds)$(id).value='';agendaPage=1;render();};
$('view-calendar').onclick=()=>setView('calendar');$('view-list').onclick=()=>setView('list');
$('agenda-sort').onchange=()=>{agendaPage=1;renderAgenda();};
$('agenda-previous').onclick=()=>{agendaPage--;renderAgenda();};$('agenda-next').onclick=()=>{agendaPage++;renderAgenda();};
$('month-picker').onchange=()=>{if(/^\d{4}-(0[1-9]|1[0-2])$/.test($('month-picker').value)){month=$('month-picker').value;selected=month+'-01';agendaPage=1;load();}};
$('export-filtered').onclick=()=>{
  const rows=[['DATA DA PROGRAMAÇÃO','EQUIPE','SE_AL','OSE','TIPO DE EQUIPE','SERVIÇO','PRIORIDADE','VALIDAÇÃO','EXECUÇÃO','OBSERVAÇÕES'],...sortedResults().map(e=>[e.day.split('-').reverse().join('/'),e.team,e.substation,e.ose,e.team_type,e.service,priorityLabels[e.priority],reviewLabels[e.review],executionLabels[e.execution],e.notes])];
  const quote=value=>{let s=String(value??'');if(/^[\s]*[=+@-]|^[\t\r\n]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};
  const content='\uFEFF'+rows.map(row=>row.map(quote).join(';')).join('\r\n');
  const url=URL.createObjectURL(new Blob([content],{type:'text/csv;charset=utf-8'})),link=document.createElement('a');link.href=url;link.download='cronograma-ptp-'+(viewMode==='week'?weekDates()[0]+'-semana':month)+'-filtrado.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
function render(){
  if(loaded)refreshFilterOptions();
  const visible=filteredEvents();
  $('month-picker').value=month;
  $('filter-summary').textContent=loaded?`${visible.length} de ${activeEvents().length} serviços ${viewMode==='week'?'da semana':'do mês'} · ${new Set(visible.map(e=>e.team)).size} equipes`:'Carregando programação…';
  const reviewed=visible.filter(e=>e.review!=='pendente').length;
  $('progress-label').textContent=`${reviewed} de ${visible.length} serviços conferidos`;
  $('review-progress').value=visible.length?Math.round(reviewed/visible.length*100):0;
  $('export-filtered').disabled=!loaded||!visible.length;
  renderAgenda();renderWeek();
  $('previous').setAttribute('aria-label',viewMode==='week'?'Semana anterior':'Mês anterior');$('next').setAttribute('aria-label',viewMode==='week'?'Próxima semana':'Próximo mês');
  const [year,m]=month.split('-').map(Number);
  $('month-title').textContent=new Intl.DateTimeFormat('pt-BR',{month:'long',year:'numeric'}).format(new Date(year,m-1,1));
  if(viewMode==='week')$('month-title').textContent='Programação semanal';
  const grid=$('calendar');
  for(const stack of grid.querySelectorAll('.day-card-list[data-populated="true"]'))dayScrollPositions.set(stack.dataset.day,stack.scrollTop);
  grid.replaceChildren();
  for(let i=0;i<new Date(year,m-1,1).getDay();i++)grid.append(node('div','','calendar-day empty'));
  for(let d=1;d<=new Date(year,m,0).getDate();d++){
    const day=`${month}-${String(d).padStart(2,'0')}`, items=visible.filter(e=>e.day===day);
    const cell=node('div',undefined,'calendar-day'+(day===selected?' selected':'')+(day===today?' today':''));
    const dayButton=node('button',undefined,'day-selector');dayButton.type='button';
    dayButton.setAttribute('aria-label',`${d}/${m}/${year}, ${items.length} serviços`);dayButton.setAttribute('aria-pressed',String(day===selected));
    dayButton.append(node('span',String(d),'date-number'),node('span',`${items.length} serviços`,'day-count'));
    dayButton.onclick=()=>{selected=day;render();};cell.append(dayButton);
    const stack=node('div',undefined,'day-card-list');stack.dataset.day=day;stack.dataset.populated=String(loaded);stack.setAttribute('aria-label',`Serviços de ${d}/${m}/${year}`);
    for(const e of items){
      const category=serviceCategory(e.service);
      const card=node('button',undefined,'calendar-service '+e.priority);card.type='button';
      card.setAttribute('aria-label',`Visualizar ${e.team}, OSE ${e.ose || 'não informada'}, prioridade ${priorityLabels[e.priority]}`);
      const title=node('span',undefined,'calendar-service-title');
      const priorityDot=node('span','','priority-dot');priorityDot.title='Prioridade: '+priorityLabels[e.priority];
      title.append(priorityDot,node('strong',e.team));
      const summary=node('span',`${e.substation} · ${e.service}`,'calendar-service-summary');summary.title=`${e.substation} · ${e.service}`;
      card.append(title,node('span',category.label,'service-category'),summary,node('span','Início previsto: '+e.day.split('-').reverse().join('/'),'calendar-service-date'));
      card.append(node('span',executionLabels[e.execution],'execution-badge '+e.execution));
      if(e.ose)card.append(node('span','OSE '+e.ose,'calendar-service-ose'));
      card.append(node('span',e.review==='coerente'?'✓ Ok':e.review==='revisar'?'! Incoerente':e.review==='improcedente'?'× Improcedente':'◷ Pendente','calendar-service-status '+e.review));
      card.onclick=()=>openDetails(e.id);
      const entry=node('div',undefined,'service-entry '+e.priority+' service-kind-'+category.key), validation=node('select',undefined,'card-validation');
      validation.setAttribute('aria-label',`Validação de ${e.team}, OSE ${e.ose || 'não informada'}`);
      for(const [value,label] of Object.entries(reviewLabels)){const option=node('option',label);option.value=value;validation.append(option);}
      validation.value=e.review;
      validation.onchange=async()=>{
        validation.disabled=true;
        try{await api('/api/ptp/'+e.id,{method:'PUT',body:JSON.stringify({...e,review:validation.value})});await load();message('ptp-message','Validação salva.',true);}
        catch(error){validation.value=e.review;validation.disabled=false;message('ptp-message',error.message);}
      };
      entry.append(card,validation);stack.append(entry);
    }
    if(!items.length)stack.append(node('span','Sem serviços nos filtros','calendar-no-service'));
    cell.append(stack);grid.append(cell);stack.scrollTop=dayScrollPositions.get(day)||0;
  }
  $('total').textContent=loaded?visible.length:'—';$('pending').textContent=loaded?visible.filter(e=>e.review==='pendente').length:'—';$('urgent').textContent=loaded?visible.filter(e=>['alta','urgente'].includes(e.priority)).length:'—';
  $('day-title').textContent='Serviços de '+selected.split('-').reverse().join('/');
  const list=$('day-events');list.replaceChildren();
  const items=visible.filter(e=>e.day===selected);
  if(!items.length)list.append(node('p',loaded?'Nenhum serviço neste dia com os filtros atuais. Selecione outra data, limpe os filtros ou adicione um serviço.':'Aguardando a leitura do cronograma.','empty-state'));
  for(const e of items){
    const card=node('article',undefined,'day-event');card.append(node('h3',e.team),node('p',`${e.substation} · ${e.team_type}${e.ose ? ' · OSE '+e.ose : ''}`,'event-meta'));
    const badges=node('div',undefined,'event-badges');badges.append(node('span','Prioridade: '+priorityLabels[e.priority],'event-badge'),node('span',reviewLabels[e.review],'event-badge'),node('span',executionLabels[e.execution],'execution-badge '+e.execution));card.append(badges,node('p',e.service));
    if(e.notes)card.append(node('p','Conferência: '+e.notes,'event-meta'));
    const controls=node('div',undefined,'event-controls'),view=node('button','Visualizar','ptp-button'),edit=node('button','Editar','ptp-button'),remove=node('button','Excluir','ptp-button');
    edit.onclick=()=>openEditor(e);remove.onclick=async()=>{if(!confirm(`Excluir o serviço de ${e.team} em ${e.day.split('-').reverse().join('/')}?`))return;remove.disabled=true;try{await api('/api/ptp/'+e.id,{method:'DELETE',body:JSON.stringify({version:e.version})});await load();}catch(error){message('ptp-message',error.message);}finally{remove.disabled=false;}};
    view.onclick=()=>openDetails(e.id);controls.append(view,edit,remove);card.append(controls);list.append(card);
  }
}
async function load(){const serial=++generation;loaded=false;events=[];allEvents=[];render();$('calendar').setAttribute('aria-busy','true');message('ptp-message','');try{const result=await api('/api/ptp?month='+month);if(serial!==generation)return;events=result.events;allEvents=result.allEvents;loaded=true;render();}catch(error){if(serial===generation)message('ptp-message',error.message);}finally{if(serial===generation)$('calendar').setAttribute('aria-busy','false');}}
function move(delta){if(viewMode==='week'){const day=new Date(selected+'T12:00:00Z');day.setUTCDate(day.getUTCDate()+delta*7);selected=day.toISOString().slice(0,10);month=selected.slice(0,7);load();return;}const [y,m]=month.split('-').map(Number);const date=new Date(y,m-1+delta,1);month=`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}`;selected=month+'-01';load();}
function openEditor(event=null){editing=event;form.reset();message('form-message','');$('editor-title').textContent=event?'Editar serviço':'Novo serviço';$('day').value=event?event.day:selected;if(event)for(const name of ['day','team','substation','team_type','service','priority','review','notes','ose','execution'])$(name).value=event[name];$('notes').required=false;$('editor').showModal();}
let viewingId=null;
function openDetails(id){
  try{
    const event=readRecords().find(e=>e.id===id);
    if(!event)throw new Error('O serviço foi removido. Atualize o calendário.');
    viewingId=id;$('details-title').textContent=event.team;
    const body=$('service-details');body.replaceChildren();
    const data=[['Data da programação',event.day.split('-').reverse().join('/')],['SE_AL / Subestação',event.substation],['OSE',event.ose||'Não informada'],['Tipo de equipe',event.team_type],['Prioridade',priorityLabels[event.priority]],['Situação da execução',executionLabels[event.execution]],['Validação de coerência',reviewLabels[event.review]],['Serviço',event.service],['Observações',event.notes||'Sem observações']];
    for(const [label,value] of data){const item=node('div',undefined,'detail-item');item.append(node('dt',label),node('dd',value));body.append(item);}
    $('details-dialog').showModal();
  }catch(error){message('ptp-message',error.message);}
}
$('details-close').onclick=()=>$('details-dialog').close();
$('details-edit').onclick=()=>{
  try{
    const event=readRecords().find(e=>e.id===viewingId);
    if(!event)throw new Error('O serviço foi removido. Atualize o calendário.');
    $('details-dialog').close();openEditor(event);
  }catch(error){$('details-dialog').close();message('ptp-message',error.message);}
};
function payload(){return {...Object.fromEntries(new FormData(form)),...(editing?{id:editing.id,version:editing.version}:{})};}
async function submit(checking){if(!form.reportValidity())return;const data=payload();$('save').disabled=$('validate').disabled=true;try{if(checking){const result=await api('/api/ptp/validate',{method:'POST',body:JSON.stringify(data)});message('form-message',result.message,true);}else{await api('/api/ptp'+(editing?'/'+editing.id:''),{method:editing?'PUT':'POST',body:JSON.stringify(data)});$('editor').close();selected=data.day;month=selected.slice(0,7);await load();}}catch(error){message('form-message',error.message);}finally{$('save').disabled=$('validate').disabled=false;}}
$('previous').onclick=()=>move(-1);$('next').onclick=()=>move(1);$('today').onclick=()=>{selected=today;month=today.slice(0,7);load();};$('refresh').onclick=load;$('new').onclick=()=>openEditor();$('close').onclick=()=>$('editor').close();$('review').onchange=()=>{$('notes').required=false;};$('validate').onclick=()=>submit(true);form.onsubmit=e=>{e.preventDefault();submit(false);};load();

window.addEventListener('storage',event=>{if(event.key===STORAGE_KEY || event.key===null)load();});
$('export').onclick=()=>{
  try {
    const raw=localStorage.getItem(STORAGE_KEY);
    const blob=new Blob([raw===null?'[]':raw],{type:'application/json'});
    const url=URL.createObjectURL(blob), link=document.createElement('a');
    link.href=url;link.download='cronograma-ptp-'+today+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  } catch {message('ptp-message','Não foi possível exportar os dados do navegador.');}
};
$('import').onclick=()=>$('backup-file').click();
$('backup-file').onchange=async event=>{
  const file=event.target.files[0];if(!file)return;
  try {
    if(file.size>5*1024*1024)throw new Error('O backup deve ter no máximo 5 MB.');
    const incoming=checkedRecords(JSON.parse(await file.text()));
    if(!confirm(`Importar ${incoming.length} serviços? Os registros atuais serão mantidos. Conflitos cancelarão a importação.`))return;
    await withStorageLock(()=>{
      const records=readRecords(), combined=[...records];
      for(const item of incoming){
        const current=records.find(e=>e.id===item.id);
        if(current){if(JSON.stringify(current)!==JSON.stringify(item))throw new Error('O backup tem versões diferentes de serviços existentes. Nenhum dado foi alterado.');}
        else combined.push(item);
      }
      writeRecords(combined);
    });
    await load();message('ptp-message','Backup importado com sucesso.',true);
  } catch(error){message('ptp-message','Não foi possível importar: '+error.message);} finally {event.target.value='';}
};

let spreadsheetResult=null, spreadsheetGeneration=0;
function analyzeSpreadsheet(result, existing) {
  const seen=new Map(existing.map(e=>[recordKey(e),e])), fresh=[], duplicates=[], conflicts=[];
  for(const raw of result.records){
    const candidate=validateEvent(raw), key=recordKey(candidate), prior=seen.get(key);
    if(prior){
      if(['day','team','substation'].every(f=>teamKey(prior[f])===teamKey(candidate[f])))duplicates.push(raw);
      else conflicts.push(raw);
    }else{seen.set(key,candidate);fresh.push(candidate);}
  }
  return {fresh,duplicates,conflicts};
}
function showSpreadsheet(result) {
  const report=analyzeSpreadsheet(result,readRecords());
  $('spreadsheet-message').textContent=`${report.fresh.length} novos · ${report.duplicates.length} duplicados ignorados · ${report.conflicts.length} OSEs com divergências · ${result.errors.length} linhas inválidas.`;
  $('spreadsheet-confirm').disabled=!report.fresh.length;
  const preview=$('spreadsheet-preview');preview.replaceChildren();
  const table=node('table'),thead=node('thead'),row=node('tr');
  for(const label of ['Equipe','Programação','SE_AL','OSE'])row.append(node('th',label));
  thead.append(row);table.append(thead);const body=node('tbody');
  for(const e of report.fresh.slice(0,100)){const tr=node('tr');for(const value of [e.team,e.day.split('-').reverse().join('/'),e.substation,e.ose])tr.append(node('td',value));body.append(tr);}
  table.append(body);preview.append(table);
  if(report.fresh.length>100)preview.append(node('p','Prévia limitada aos primeiros 100 serviços; todos os novos serão importados.','field-help'));
  for(const e of report.conflicts.slice(0,100))preview.append(node('p',`Linha ${e.row} — OSE ${e.ose}: equipe, data ou SE_AL diverge do registro já encontrado. Revise essa OSE; a linha não será importada.`,'field-help'));
  for(const e of result.errors.slice(0,100))preview.append(node('p',`Linha ${e.row}: ${e.message}`,'field-help'));
  if(report.conflicts.length>100 || result.errors.length>100)preview.append(node('p','A lista de problemas mostra os primeiros 100 casos de cada categoria. Corrija a planilha e analise novamente.','field-help'));
}
let cancelSpreadsheetRead=null;
function parseSpreadsheetLocally(file,sheet) {
  if(cancelSpreadsheetRead)cancelSpreadsheetRead();
  return new Promise((resolve,reject)=>{
    const worker=new Worker('/static/ptp-spreadsheet-worker.js');
    const finish=(error,result)=>{clearTimeout(timer);worker.terminate();cancelSpreadsheetRead=null;error?reject(error):resolve(result);};
    const timer=setTimeout(()=>finish(new Error('A leitura demorou demais. Remova imagens e abas desnecessárias ou salve a aba desejada como CSV.')),120000);
    cancelSpreadsheetRead=()=>finish(new Error('Leitura cancelada.'));
    worker.onmessage=event=>event.data.failure?finish(new Error(event.data.failure)):finish(null,event.data);
    worker.onerror=()=>finish(new Error('Não foi possível carregar o leitor de planilhas. Atualize a página e tente novamente.'));
    worker.postMessage({file,sheet});
  });
}
async function readSpreadsheet(sheet='') {
  const file=$('spreadsheet-file').files[0];if(!file){spreadsheetGeneration++;spreadsheetResult=null;$('spreadsheet-confirm').disabled=true;return;}
  const serial=++spreadsheetGeneration;spreadsheetResult=null;
  $('spreadsheet-confirm').disabled=true;$('spreadsheet-sheet').disabled=true;
  $('spreadsheet-message').textContent='Lendo e conferindo a planilha…';$('spreadsheet-preview').replaceChildren();
  try {
    if(file.size>25*1024*1024)throw new Error('A planilha deve ter no máximo 25 MB.');
    const result=await parseSpreadsheetLocally(file,sheet);if(serial!==spreadsheetGeneration)return;
    const select=$('spreadsheet-sheet');select.replaceChildren();
    for(const name of result.sheets){const option=node('option',name);option.value=name;select.append(option);}
    select.value=result.sheet;select.disabled=false;
    spreadsheetResult=result;showSpreadsheet(result);
  }catch(error){if(serial===spreadsheetGeneration){$('spreadsheet-message').textContent=error.message;$('spreadsheet-confirm').disabled=true;}}
}
$('spreadsheet-open').onclick=()=>{$('spreadsheet-dialog').showModal();if(!spreadsheetResult && $('spreadsheet-file').files[0])readSpreadsheet();};
$('spreadsheet-close').onclick=()=>$('spreadsheet-dialog').close();
$('spreadsheet-dialog').addEventListener('close',()=>{spreadsheetGeneration++;if(cancelSpreadsheetRead)cancelSpreadsheetRead();});
$('spreadsheet-file').onchange=()=>readSpreadsheet();
$('spreadsheet-sheet').onchange=event=>readSpreadsheet(event.target.value);
$('spreadsheet-confirm').onclick=async()=>{
  if(!spreadsheetResult)return;
  $('spreadsheet-confirm').disabled=true;
  try{
    let report;
    await withStorageLock(()=>{
      const existing=readRecords();report=analyzeSpreadsheet(spreadsheetResult,existing);
      if(report.fresh.length)writeRecords([...existing,...report.fresh.map(e=>({...e,id:crypto.randomUUID(),version:1}))]);
    });
    if(report.fresh.length){selected=report.fresh.map(e=>e.day).sort()[0];month=selected.slice(0,7);}
    await load();
    showSpreadsheet(spreadsheetResult);
    $('spreadsheet-message').textContent=`${report.fresh.length} serviços importados. ${report.duplicates.length} duplicados ignorados. ${report.conflicts.length} divergências e ${spreadsheetResult.errors.length} linhas inválidas não foram importadas.`;
    message('ptp-message',`${report.fresh.length} serviços importados da planilha e salvos neste navegador.`,true);
  }catch(error){$('spreadsheet-message').textContent=error.message;$('spreadsheet-confirm').disabled=false;}
};
