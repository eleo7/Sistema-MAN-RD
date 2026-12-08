(() => {
 const ACTOR='man-rd-actor',AUTH_EVENT='man-rd-auth-change',ACCESS='man-rd-access-session',THEME='man-rd-theme',localMural='man-rd-home-v1',localPTP='man-rd-ptp-v1';
 let actor='';try{actor=localStorage.getItem(ACTOR)||sessionStorage.getItem(ACTOR)||'';if(actor)localStorage.setItem(ACTOR,actor);}catch{}
 let token='';try{token=sessionStorage.getItem(ACCESS)||'';}catch{}
 let remembered=false,ready=Promise.resolve(),accessGeneration=0;
 const themes=['green','blue','dark','system'],media=matchMedia('(prefers-color-scheme: dark)');
 let theme='green';try{theme=localStorage.getItem(THEME)||'green';}catch{}
 function applyTheme(){if(!themes.includes(theme))theme='green';document.documentElement.dataset.theme=theme==='system'?(media.matches?'dark':'green'):theme;}
 applyTheme();media.addEventListener('change',applyTheme);
 window.addEventListener('storage',event=>{if(event.key===THEME){theme=event.newValue||'green';applyTheme();const select=document.getElementById('settings-theme');if(select)select.value=theme;}});
 const $=id=>document.getElementById(id),emit=()=>window.dispatchEvent(new Event('settings:updated'));
 function say(id,message){$(id).textContent=message;}
 function localRecords(key){const result=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(result)||result.length>10000)throw Error('Os dados locais estão inválidos ou excedem o limite. Baixe uma cópia antes de corrigir.');return result;}
 async function request(url,options={}){
  const response=await fetch(url,{...options,cache:'no-store',headers:{'Content-Type':'application/json',...(options.method?{'X-Mural-Token':token,'X-PTP-Actor':encodeURIComponent(actor)}:{}),...options.headers}});
  if(response.status===204)return;
  const data=await response.json().catch(()=>({error:'Não foi possível acessar o servidor.'}));if(!response.ok)throw Error(data.error||'Não foi possível concluir a operação.');return data;
 }
 function accessStatus(){const el=$('settings-access-status');if(el)el.textContent=remembered?'Acesso autorizado neste navegador por até 30 dias.':'Modo de consulta. Informe a chave uma vez para autorizar este navegador.';}
 function broadcast(){try{localStorage.setItem(AUTH_EVENT,String(Date.now())+Math.random());}catch{}}
 async function refreshAccess(migrate=false){
  const serial=++accessGeneration;
  try{
   let valid=false;
   if(migrate&&token){await request('/api/settings/access',{method:'POST',headers:{'X-Mural-Token':token}});valid=true;}
   else valid=Boolean((await request('/api/settings/access')).authorized);
   if(serial!==accessGeneration)return;remembered=valid;
   if(remembered){token='';try{sessionStorage.removeItem(ACCESS);}catch{}}
   accessStatus();
  }catch{const el=$('settings-access-status');if(el)el.textContent='Não foi possível verificar o acesso. Tente novamente quando a conexão voltar.';}
  finally{if(migrate){token='';try{sessionStorage.removeItem(ACCESS);}catch{}}}
 }
 window.addEventListener('storage',event=>{if(event.key===AUTH_EVENT){ready=ready.then(()=>refreshAccess());}if(event.key===ACTOR){actor=event.newValue||'';if($('settings-actor'))$('settings-actor').value=actor;}});
 window.addEventListener('focus',()=>{ready=ready.then(()=>refreshAccess());});
 function counts(){for(const [key,id,button,label] of [[localMural,'settings-local-mural','settings-publish-mural','conteúdos do mural'],[localPTP,'local-ptp-count','publish-local-ptp','serviços do cronograma']]){try{const records=localRecords(key);say(id,`${records.length} ${label} salvos neste navegador.`);$(button).disabled=!records.length;}catch(error){say(id,error.message);$(button).disabled=true;}}}
 async function importPTP(records,mode){
  const report={inserted:0,duplicates:0,conflicts:[]};$('sync-conflicts').replaceChildren();
  try{for(let offset=0;offset<records.length;offset+=100){say('sync-feedback',`Publicando lote ${Math.floor(offset/100)+1} de ${Math.ceil(records.length/100)}…`);const batch=await request('/api/ptp/import',{method:'POST',body:JSON.stringify({mode,records:records.slice(offset,offset+100)})});report.inserted+=batch.inserted;report.duplicates+=batch.duplicates;report.conflicts.push(...batch.conflicts);}return report;}
  catch(error){throw Error(`${error.message} ${report.inserted} serviços confirmados nos lotes anteriores. Você pode tentar novamente sem duplicar os já publicados.`);}
  finally{say('sync-feedback',`${report.inserted} publicados · ${report.duplicates} duplicados ignorados · ${report.conflicts.length} divergências não importadas.`);for(const item of report.conflicts.slice(0,100)){const line=document.createElement('p');line.textContent=`OSE ${item.ose||'não informada'} · ${item.team} · ${item.day}: registro divergente preservado.`;$('sync-conflicts').append(line);}if(report.conflicts.length>100)$('sync-conflicts').append(document.createTextNode('Mostrando as primeiras 100 divergências.'));}
 }
 window.AppSettings={token:()=>token,actor:()=>actor,ready:()=>ready,hasAccess:()=>remembered||Boolean(token),ptpAccessIssue:()=>!(remembered||token)?'Aplique sua chave de edição em Configurações.':actor.trim().length<2?'Salve seu nome em Configurações → Responsável pelas alterações.':'',request,importPTP,open:()=>{counts();$('settings-dialog').showModal();}};
 ready=refreshAccess(true);
 document.addEventListener('DOMContentLoaded',()=>{
  $('settings-open').onclick=AppSettings.open;$('settings-close').onclick=()=>$('settings-dialog').close();
  const status=accessStatus;status();
  $('settings-actor').value=actor;$('settings-save-actor').onclick=()=>{const name=$('settings-actor').value.trim();if(name.length<2||name.length>120){say('settings-actor-status','Informe seu nome, de 2 a 120 caracteres.');return;}try{localStorage.setItem(ACTOR,name);actor=name;say('settings-actor-status','Responsável salvo neste navegador.');}catch{say('settings-actor-status','Não foi possível salvar o responsável.');}};
  $('settings-theme').value=theme;$('settings-theme').onchange=event=>{theme=event.target.value;applyTheme();try{localStorage.setItem(THEME,theme);}catch{say('settings-access-status','Tema aplicado, mas o navegador não permitiu salvar a preferência.');}};
  $('settings-access').onsubmit=async event=>{event.preventDefault();const button=event.target.querySelector('[type=submit]');button.disabled=true;const candidate=$('settings-token').value;try{await ready;await request('/api/settings/access',{method:'POST',headers:{'X-Mural-Token':candidate}});token='';try{sessionStorage.removeItem(ACCESS);}catch{}await refreshAccess();if(!remembered)throw Error('O navegador não guardou a autorização. Permita cookies deste site e tente novamente.');$('settings-token').value='';status();broadcast();emit();}catch(error){say('settings-access-status',error.message);}finally{button.disabled=false;}};
  $('settings-forget').onclick=async()=>{const button=$('settings-forget');button.disabled=true;try{await ready;await request('/api/settings/access',{method:'DELETE'});token='';remembered=false;actor='';$('settings-actor').value='';try{sessionStorage.removeItem(ACCESS);sessionStorage.removeItem(ACTOR);localStorage.removeItem(ACTOR);}catch{}$('settings-token').value='';status();broadcast();emit();}catch(error){say('settings-access-status','Não foi possível encerrar o acesso: '+error.message);}finally{button.disabled=false;}};
  $('settings-publish-mural').onclick=async()=>{
   let count=0;const button=$('settings-publish-mural');
   try{const records=localRecords(localMural);if(!records.length||!confirm(`Publicar ${records.length} conteúdos do mural para todos os usuários?`))return;button.disabled=true;for(const post of records){await request('/api/mural',{method:'POST',body:JSON.stringify({title:post.title,text:post.text||'',link:post.link||'',image:post.image||''})});count++;}say('settings-mural-feedback',`${count} conteúdos publicados. Cópias locais preservadas.`);emit();}
   catch(error){say('settings-mural-feedback',`${count} conteúdos confirmados. ${error.message} Repetir não duplica conteúdos idênticos.`);}finally{counts();}
  };
  $('publish-local-ptp').onclick=async()=>{try{const records=localRecords(localPTP);if(!records.length||!confirm(`Publicar ${records.length} serviços para todos os usuários? As cópias locais serão preservadas.`))return;$('publish-local-ptp').disabled=true;await importPTP(records,'local');emit();}catch(error){say('sync-feedback',error.message);}finally{counts();}};
  $('export-local-ptp').onclick=()=>{try{const url=URL.createObjectURL(new Blob([localStorage.getItem(localPTP)||'[]'],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='cronograma-local.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(error){say('sync-feedback',error.message);}};
  counts();
 });
})();
