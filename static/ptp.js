const $ = (id) => document.getElementById(id);
const priorityLabels = {baixa:'Baixa', media:'Média', alta:'Alta', urgente:'Urgente'};
const reviewLabels = {pendente:'Pendente de conferência', coerente:'Conferido — coerente', revisar:'Necessita revisão'};
const today = new Intl.DateTimeFormat('en-CA', {timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
let selected = today, month = today.slice(0,7), events = [], editing = null, generation = 0, loaded = false;
const form = $('ptp-form');
function node(tag, text, cls) {const el=document.createElement(tag); if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function message(id, text, success=false){const el=$(id);el.textContent=text;el.hidden=!text;el.classList.toggle('success',success);}
const STORAGE_KEY = 'man-rd-ptp-v1';
const fields = ['day','team','substation','team_type','service','priority','review','notes'];
const teamKey = value => value.normalize('NFKC').toLocaleLowerCase('pt-BR').trim().replace(/\s+/g,' ');
function validateEvent(raw) {
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error('Agendamento inválido.');
  const result = {};
  for (const field of fields) {
    if(typeof raw[field] !== 'string') throw new Error('Campos do agendamento inválidos.');
    const value=raw[field].trim();
    if((!value && field!=='notes') || value.length>(['service','notes'].includes(field)?3000:160)) throw new Error('Preencha os campos obrigatórios e confira o tamanho dos textos.');
    result[field]=value;
  }
  const date = new Date(result.day+'T12:00:00Z');
  if(!/^\d{4}-\d{2}-\d{2}$/.test(result.day) || !Number.isFinite(date.getTime()) || date.toISOString().slice(0,10)!==result.day) throw new Error('Data inválida.');
  if(!Object.hasOwn(priorityLabels,result.priority) || !Object.hasOwn(reviewLabels,result.review)) throw new Error('Prioridade ou conferência inválida.');
  if(result.review==='revisar' && !result.notes) throw new Error('Descreva nas observações o que precisa ser revisado.');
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
    const e=validateEvent(raw), key=e.day+'|'+teamKey(e.team);
    if(!e.id || ids.has(e.id) || teams.has(key)) throw new Error('O cronograma contém identificadores repetidos ou conflito de equipe no mesmo dia.');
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
    if(!options.method)return {events:records.filter(e=>e.day.startsWith(new URL(url,location.origin).searchParams.get('month')+'-')).sort((a,b)=>a.day.localeCompare(b.day)||a.team.localeCompare(b.team))};
    const raw=JSON.parse(options.body), id=url.split('/').pop(), current=records.find(e=>e.id===id);
    if(options.method==='DELETE') {
      if(!current || raw.version!==current.version)throw new Error('O agendamento mudou ou foi removido. Atualize o calendário.');
      writeRecords(records.filter(e=>e.id!==id));return null;
    }
    const data=validateEvent(raw), checking=id==='validate';
    if(options.method==='PUT' && (!current || current.version!==raw.version))throw new Error('O agendamento foi alterado em outra aba. Atualize antes de editar.');
    if(records.some(e=>e.day===data.day && teamKey(e.team)===teamKey(data.team) && e.id!==(checking?data.id:current?.id)))throw new Error('Conflito: esta equipe já tem um serviço programado neste dia.');
    if(checking)return {message:'Campos completos e nenhuma duplicidade de equipe neste dia. A conferência técnica deve ser registrada no campo de coerência.'};
    const saved={...data,id:current?.id||crypto.randomUUID(),version:current?current.version+1:1};
    writeRecords([...records.filter(e=>e.id!==saved.id),saved]);return {event:saved};
  });
}
function render(){
  const [year,m]=month.split('-').map(Number);
  $('month-title').textContent=new Intl.DateTimeFormat('pt-BR',{month:'long',year:'numeric'}).format(new Date(year,m-1,1));
  const grid=$('calendar');grid.replaceChildren();
  for(let i=0;i<new Date(year,m-1,1).getDay();i++)grid.append(node('div','','calendar-day empty'));
  for(let d=1;d<=new Date(year,m,0).getDate();d++){
    const day=`${month}-${String(d).padStart(2,'0')}`, items=events.filter(e=>e.day===day);
    const cell=node('button',undefined,'calendar-day'+(day===selected?' selected':'')+(day===today?' today':''));cell.type='button';
    cell.setAttribute('aria-label',`${d}/${m}/${year}, ${items.length} serviços`);cell.setAttribute('aria-pressed',String(day===selected));
    cell.append(node('span',String(d),'date-number'));
    for(const e of items.slice(0,3)){const chip=node('span',e.team+' · '+e.substation,'event-chip '+e.priority);chip.title=`${e.team} — ${e.substation} — ${e.team_type} — ${priorityLabels[e.priority]}`;cell.append(chip);}
    if(items.length>3)cell.append(node('span',`+ ${items.length-3} serviços`,'more-events'));
    cell.onclick=()=>{selected=day;render();};grid.append(cell);
  }
  $('total').textContent=loaded?events.length:'—';$('pending').textContent=loaded?events.filter(e=>e.review!=='coerente').length:'—';$('urgent').textContent=loaded?events.filter(e=>['alta','urgente'].includes(e.priority)).length:'—';
  $('day-title').textContent='Serviços de '+selected.split('-').reverse().join('/');
  const list=$('day-events');list.replaceChildren();
  const items=events.filter(e=>e.day===selected);
  if(!items.length)list.append(node('p',loaded?'Nenhum serviço programado. Clique em “Novo serviço” para adicionar.':'Aguardando a leitura do cronograma.','empty-state'));
  for(const e of items){
    const card=node('article',undefined,'day-event');card.append(node('h3',e.team),node('p',`${e.substation} · ${e.team_type}`,'event-meta'));
    const badges=node('div',undefined,'event-badges');badges.append(node('span','Prioridade: '+priorityLabels[e.priority],'event-badge'),node('span',reviewLabels[e.review],'event-badge'));card.append(badges,node('p',e.service));
    if(e.notes)card.append(node('p','Conferência: '+e.notes,'event-meta'));
    const controls=node('div',undefined,'event-controls'),edit=node('button','Editar','ptp-button'),remove=node('button','Excluir','ptp-button');
    edit.onclick=()=>openEditor(e);remove.onclick=async()=>{if(!confirm(`Excluir o serviço de ${e.team} em ${e.day.split('-').reverse().join('/')}?`))return;remove.disabled=true;try{await api('/api/ptp/'+e.id,{method:'DELETE',body:JSON.stringify({version:e.version})});await load();}catch(error){message('ptp-message',error.message);}finally{remove.disabled=false;}};
    controls.append(edit,remove);card.append(controls);list.append(card);
  }
}
async function load(){const serial=++generation;loaded=false;events=[];render();$('calendar').setAttribute('aria-busy','true');message('ptp-message','');try{const result=await api('/api/ptp?month='+month);if(serial!==generation)return;events=result.events;loaded=true;render();}catch(error){if(serial===generation)message('ptp-message',error.message);}finally{if(serial===generation)$('calendar').setAttribute('aria-busy','false');}}
function move(delta){const [y,m]=month.split('-').map(Number);const date=new Date(y,m-1+delta,1);month=`${date.getFullYear()}-${String(date.getMonth()+1).padStart(2,'0')}`;selected=month+'-01';load();}
function openEditor(event=null){editing=event;form.reset();message('form-message','');$('editor-title').textContent=event?'Editar serviço':'Novo serviço';$('day').value=event?event.day:selected;if(event)for(const name of ['day','team','substation','team_type','service','priority','review','notes'])$(name).value=event[name];$('notes').required=$('review').value==='revisar';$('editor').showModal();}
function payload(){return {...Object.fromEntries(new FormData(form)),...(editing?{id:editing.id,version:editing.version}:{})};}
async function submit(checking){if(!form.reportValidity())return;const data=payload();$('save').disabled=$('validate').disabled=true;try{if(checking){const result=await api('/api/ptp/validate',{method:'POST',body:JSON.stringify(data)});message('form-message',result.message,true);}else{await api('/api/ptp'+(editing?'/'+editing.id:''),{method:editing?'PUT':'POST',body:JSON.stringify(data)});$('editor').close();selected=data.day;month=selected.slice(0,7);await load();}}catch(error){message('form-message',error.message);}finally{$('save').disabled=$('validate').disabled=false;}}
$('previous').onclick=()=>move(-1);$('next').onclick=()=>move(1);$('today').onclick=()=>{selected=today;month=today.slice(0,7);load();};$('refresh').onclick=load;$('new').onclick=()=>openEditor();$('close').onclick=()=>$('editor').close();$('review').onchange=()=>{$('notes').required=$('review').value==='revisar';};$('validate').onclick=()=>submit(true);form.onsubmit=e=>{e.preventDefault();submit(false);};load();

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
