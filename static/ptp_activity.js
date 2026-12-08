(() => {
 const currentDate=()=>new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date());
 const active=e=>!['concluido','cancelado'].includes(e.execution);
 function conflicts(){const groups=new Map();for(const e of allEvents.filter(active)){const key=e.day+'|'+teamKey(e.team);if(!groups.has(key))groups.set(key,new Set());groups.get(key).add(teamKey(e.substation));}return groups;}
 let groups=new Map(),alertDay=currentDate();
 function labels(e){const result=[];if(!active(e))return result;if(e.day<alertDay)result.push('⚠ Atrasado');if(e.review==='pendente')result.push('◷ Validação pendente');if((groups.get(e.day+'|'+teamKey(e.team))?.size||0)>1)result.push('⚠ Possível conflito de equipe');return result;}
 function render(visible){alertDay=currentDate();groups=conflicts();const rows=visible||filteredEvents();const summary=$('ptp-alert-summary');summary.replaceChildren();for(const [label,test] of [['Atrasados',e=>active(e)&&e.day<alertDay],['Validações pendentes',e=>active(e)&&e.review==='pendente'],['Possíveis conflitos',e=>active(e)&&(groups.get(e.day+'|'+teamKey(e.team))?.size||0)>1]]){const item=node('div');item.append(node('strong',String(rows.filter(test).length)),node('span',label));summary.append(item);}}
 // Recompute labels from all services before cards are drawn, including peers hidden by filters.
 window.PTPActivity={render,prepare:()=>{alertDay=currentDate();groups=conflicts();},labels};
 render();let polling=false,quietUntil=0,lastDay=currentDate();
 document.addEventListener('wheel',()=>{quietUntil=Date.now()+1500;},{passive:true});
 async function poll(){
  if(polling||activeLoads||pendingPTPWrites||document.hidden||Date.now()<quietUntil||document.querySelector('dialog[open]'))return;
  polling=true;
  try{const revision=await requestShared('/api/ptp/revision');if(document.querySelector('dialog[open]')||activeLoads)return;
   if(revision.revision!==lastRevision)await load(true);
   else{$('auto-status').textContent='Verificado às '+new Date().toLocaleTimeString('pt-BR')+' · atualização automática a cada 15 segundos';if(lastDay!==currentDate()){lastDay=currentDate();$('refresh').click();}}
  }catch(error){$('auto-status').textContent='Não foi possível buscar atualizações. Nova tentativa automática em 15 segundos.';}
  finally{polling=false;}
 }
 let timer=setInterval(poll,15000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)poll();});window.addEventListener('pagehide',()=>{clearInterval(timer);timer=null;});window.addEventListener('pageshow',()=>{if(!timer)timer=setInterval(poll,15000);});
 const actions={baseline:'Situação inicial',created:'Criado',imported:'Importado',updated:'Editado',validated:'Validação alterada',deleted:'Excluído',restored:'Restaurado'};
 let mode='history',eventId=null,cursor=null,currentVersion=null,busy=false,serial=0;
 const dateLabel=value=>new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(value));
 async function recover(id,version,historyId=null){
  if(!confirm(historyId?'Restaurar os dados desta versão? A versão atual ficará preservada no histórico.':'Restaurar este serviço da lixeira?'))return;
  try{await api('/api/ptp/'+id+'/restore',{method:'POST',body:JSON.stringify({version,history_id:historyId})});await load();await fetchActivity();$('activity-message').textContent='Serviço restaurado. A recuperação também foi registrada no histórico.';}
  catch(error){$('activity-message').textContent=error.message;}
 }
 function historyCard(item){
  const card=node('article',undefined,'activity-entry');card.append(node('h3',`${actions[item.action]||item.action} · ${item.data.team} · OSE ${item.data.ose||'não informada'}`),node('p',`${dateLabel(item.created_at)} · ${item.actor} · versão ${item.version}`));
  const detail=node('details');detail.append(node('summary','Ver dados desta versão'));const dl=node('dl');
  for(const [key,label] of [['day','Data'],['team','Equipe'],['substation','SE_AL'],['service','Serviço'],['team_type','Tipo de equipe'],['priority','Prioridade'],['review','Validação'],['execution','Execução'],['notes','Observações']]){dl.append(node('dt',label),node('dd',key==='priority'?priorityLabels[item.data[key]]:key==='review'?reviewLabels[item.data[key]]:key==='execution'?executionLabels[item.data[key]]:item.data[key]||'—'));}detail.append(dl);card.append(detail);
  const button=node('button',eventId?'Restaurar esta versão':'Histórico deste serviço','ptp-button');button.type='button';
  if(eventId){button.disabled=!currentVersion||item.version===currentVersion;button.onclick=async()=>{button.disabled=true;await recover(item.event_id,currentVersion,item.id);button.disabled=false;};}
  else button.onclick=()=>open('history',item.event_id);
  card.append(button);return card;
 }
 async function fetchActivity(more=false){
  if(busy)return;busy=true;const ticket=++serial;$('activity-more').disabled=true;
  if(!more){cursor=null;$('activity-list').replaceChildren();}$('activity-message').textContent='Carregando…';
  try{let path=mode==='trash'?'/api/ptp/trash':eventId?'/api/ptp/'+eventId+'/history':'/api/ptp/history';if(cursor)path+='?'+(mode==='trash'?'after=':'before=')+encodeURIComponent(cursor);
   const result=await requestShared(path);if(ticket!==serial)return;currentVersion=result.current_version;cursor=result.next;
   const entries=mode==='trash'?result.events:result.history;
   for(const item of entries){if(mode==='history')$('activity-list').append(historyCard(item));else{const card=node('article',undefined,'activity-entry');card.append(node('h3',`${item.team} · OSE ${item.ose||'não informada'}`),node('p',`${item.day} · ${item.substation} · Excluído em ${dateLabel(item.deleted_at)}`),node('p',item.service));const restore=node('button','Restaurar serviço','ptp-button');restore.onclick=async()=>{restore.disabled=true;await recover(item.id,item.version);restore.disabled=false;};const history=node('button','Ver histórico','ptp-button');history.onclick=()=>open('history',item.id);card.append(restore,history);$('activity-list').append(card);}}
   $('activity-message').textContent=entries.length?'Histórico registrado desde a ativação deste recurso.':'Nenhum registro encontrado.';$('activity-more').hidden=!cursor;
  }catch(error){$('activity-message').textContent=error.message;}
  finally{busy=false;$('activity-more').disabled=false;}
 }
 function open(nextMode='history',id=null){if(busy)return;mode=nextMode;eventId=id;$('activity-title').textContent=mode==='trash'?'Serviços excluídos':id?'Histórico do serviço':'Histórico de alterações';if(!$('activity-dialog').open)$('activity-dialog').showModal();fetchActivity();}
 $('activity-open').onclick=()=>open();$('activity-close').onclick=()=>$('activity-dialog').close();$('activity-history').onclick=()=>open();$('activity-trash').onclick=()=>open('trash');$('activity-more').onclick=()=>fetchActivity(true);
 $('details-history').onclick=()=>{$('details-dialog').close();open('history',viewingId);};
})();
