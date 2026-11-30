const $ = (id) => document.getElementById(id);
const priorityLabels = {baixa:'Baixa', media:'Média', alta:'Alta', urgente:'Urgente'};
const reviewLabels = {pendente:'Pendente de conferência', coerente:'Conferido — coerente', revisar:'Necessita revisão'};
const today = new Intl.DateTimeFormat('en-CA', {timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
let selected = today, month = today.slice(0,7), events = [], editing = null, generation = 0, loaded = false;
const form = $('ptp-form');
function node(tag, text, cls) {const el=document.createElement(tag); if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function message(id, text, success=false){const el=$(id);el.textContent=text;el.hidden=!text;el.classList.toggle('success',success);}
async function api(url, options={}) {
  const response=await fetch(url, {...options,headers:{'Content-Type':'application/json'},cache:'no-store'});
  if(response.status===204)return null;
  const data=await response.json().catch(()=>({errors:['Resposta inesperada do servidor.']}));
  if(!response.ok)throw new Error((data.errors||['Falha ao acessar o cronograma.']).join('\n'));
  return data;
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
