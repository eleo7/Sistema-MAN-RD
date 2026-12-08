(() => {
 const ACCESS='man-rd-access-session',THEME='man-rd-theme',localMural='man-rd-home-v1',localPTP='man-rd-ptp-v1';
 let actor='';try{actor=sessionStorage.getItem('man-rd-actor')||'';}catch{}
 let token='';try{token=sessionStorage.getItem(ACCESS)||'';}catch{}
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
 function counts(){for(const [key,id,button,label] of [[localMural,'settings-local-mural','settings-publish-mural','conteúdos do mural'],[localPTP,'local-ptp-count','publish-local-ptp','serviços do cronograma']]){try{const records=localRecords(key);say(id,`${records.length} ${label} salvos neste navegador.`);$(button).disabled=!records.length;}catch(error){say(id,error.message);$(button).disabled=true;}}}
 async function importPTP(records,mode){
  const report={inserted:0,duplicates:0,conflicts:[]};$('sync-conflicts').replaceChildren();
  try{for(let offset=0;offset<records.length;offset+=100){say('sync-feedback',`Publicando lote ${Math.floor(offset/100)+1} de ${Math.ceil(records.length/100)}…`);const batch=await request('/api/ptp/import',{method:'POST',body:JSON.stringify({mode,records:records.slice(offset,offset+100)})});report.inserted+=batch.inserted;report.duplicates+=batch.duplicates;report.conflicts.push(...batch.conflicts);}return report;}
  catch(error){throw Error(`${error.message} ${report.inserted} serviços confirmados nos lotes anteriores. Você pode tentar novamente sem duplicar os já publicados.`);}
  finally{say('sync-feedback',`${report.inserted} publicados · ${report.duplicates} duplicados ignorados · ${report.conflicts.length} divergências não importadas.`);for(const item of report.conflicts.slice(0,100)){const line=document.createElement('p');line.textContent=`OSE ${item.ose||'não informada'} · ${item.team} · ${item.day}: registro divergente preservado.`;$('sync-conflicts').append(line);}if(report.conflicts.length>100)$('sync-conflicts').append(document.createTextNode('Mostrando as primeiras 100 divergências.'));}
 }
 window.AppSettings={token:()=>token,actor:()=>actor,ptpAccessIssue:()=>!token?'Aplique sua chave de edição em Configurações.':actor.trim().length<2?'Salve seu nome em Configurações → Responsável pelas alterações.':'',request,importPTP,open:()=>{counts();$('settings-dialog').showModal();}};
 document.addEventListener('DOMContentLoaded',()=>{
  $('settings-open').onclick=AppSettings.open;$('settings-close').onclick=()=>$('settings-dialog').close();
  const status=()=>say('settings-access-status',token?'Chave aplicada nesta sessão.':'Modo de consulta. Informe a chave para habilitar edição.');status();
  $('settings-actor').value=actor;$('settings-save-actor').onclick=()=>{const name=$('settings-actor').value.trim();if(name.length<2||name.length>120){say('settings-actor-status','Informe seu nome, de 2 a 120 caracteres.');return;}try{sessionStorage.setItem('man-rd-actor',name);actor=name;say('settings-actor-status','Responsável salvo nesta sessão.');}catch{say('settings-actor-status','Não foi possível salvar o responsável.');}};
  $('settings-theme').value=theme;$('settings-theme').onchange=event=>{theme=event.target.value;applyTheme();try{localStorage.setItem(THEME,theme);}catch{say('settings-access-status','Tema aplicado, mas o navegador não permitiu salvar a preferência.');}};
  $('settings-access').onsubmit=async event=>{event.preventDefault();const button=event.target.querySelector('[type=submit]');button.disabled=true;const candidate=$('settings-token').value;try{await request('/api/settings/access',{method:'POST',headers:{'X-Mural-Token':candidate}});try{sessionStorage.setItem(ACCESS,candidate);}catch{throw Error('O navegador bloqueou o armazenamento da sessão. Libere-o para manter a chave entre menus.');}token=candidate;$('settings-token').value='';status();emit();}catch(error){say('settings-access-status',error.message);}finally{button.disabled=false;}};
  $('settings-forget').onclick=()=>{token='';actor='';$('settings-actor').value='';try{sessionStorage.removeItem(ACCESS);sessionStorage.removeItem('man-rd-actor');}catch{}$('settings-token').value='';status();emit();};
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
