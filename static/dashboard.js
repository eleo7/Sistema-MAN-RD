(() => {
 const $=id=>document.getElementById(id);
 const source={reference:'Plano de Manutenção 2026 · Print de referência',rows:[
 ['GYN',96.7,89.8,83.2,13.61],['MET',100,90.7,84.4,15],['MOR',94.4,85.9,75.3,9.21],['RIO',98.4,89.5,76.1,13.44],['IPO',96.9,86.6,75.4,10.39],['MBL',95.6,86.7,70.7,9.54],['URU',100,87.8,78,12.46],['ANA',99.9,84.6,74.9,10.27],['FOR',95.5,86.9,72.4,9.76],['LUZ',99.6,88,68.8,11.38],['EQTL GO',98,87.8,78.2,11.8]
 ].map(([region,completed,efficiency,adherence,efficacy])=>({region,completed,efficiency,adherence,efficacy}))};
 const fields=['completed','efficiency','adherence','efficacy'],labels=['Circuitos concluídos','Eficiência dos circuitos','Aderência da execução','Eficácia PMRD'],targets=[95,88,70];
 let data=structuredClone(source),pending=null,updated='';
 const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
 const format=(value,index)=>new Intl.NumberFormat('pt-BR',{minimumFractionDigits:index===3?2:1,maximumFractionDigits:index===3?2:1}).format(value)+(index===3?'':'%');
 for(const row of source.rows){const option=node('option',row.region);option.value=row.region;$('dashboard-region').append(option);}
 function visible(){let rows=data.rows.filter(row=>!$('dashboard-region').value||row.region===$('dashboard-region').value);const sort=$('dashboard-sort').value;if(sort!=='original')rows=[...rows].sort((a,b)=>b[sort]-a[sort]);return rows;}
 function render(){
  $('dashboard-reference').textContent=data.reference;
  const selected=data.rows.find(row=>row.region===($('dashboard-region').value||'EQTL GO'));
  $('dashboard-kpis').replaceChildren();fields.forEach((field,i)=>{const card=node('div',undefined,'dashboard-kpi');card.append(node('span',labels[i]),node('strong',format(selected[field],i)),node('small',selected.region+(i<3?' · Meta '+targets[i]+'%':' · Resultado informado')));if(i<3)card.classList.add(selected[field]>=targets[i]?'met':'below');$('dashboard-kpis').append(card);});
  const rows=visible();$('dashboard-body').replaceChildren();
  for(const row of rows){const tr=node('tr');if(row.region==='EQTL GO')tr.className='consolidated';tr.append(node('th',row.region));fields.forEach((field,i)=>{const td=node('td'),value=row[field];if(i<3){const wrap=node('div',undefined,'metric-cell'),track=node('div',undefined,'metric-track'),bar=node('span',undefined,value>=targets[i]?'met':'below'),target=node('i');bar.style.width=Math.min(100,value)+'%';target.style.left=targets[i]+'%';track.append(bar,target);track.setAttribute('aria-hidden','true');wrap.append(track,node('strong',format(value,i)));td.append(wrap);td.title=value>=targets[i]?'Meta atingida':'Abaixo da meta';}else td.append(node('strong',format(value,i)));tr.append(td);});$('dashboard-body').append(tr);}
  const regionalRows=rows.filter(row=>row.region!=='EQTL GO');$('dashboard-summary').textContent=regionalRows.length?`${regionalRows.filter(row=>fields.slice(0,3).every((f,i)=>row[f]>=targets[i])).length} de ${regionalRows.length} regionais exibidas atingem as três metas.`:'Consolidado EQTL GO informado no relatório.';
 }
 function discard(){pending=null;$('dashboard-review').hidden=true;$('dashboard-import-source').textContent='';$('dashboard-editor').replaceChildren();}
 async function api(options={},path='/api/mural/dashboard'){const response=await fetch(path,{...options,cache:'no-store',headers:{...(options.body instanceof FormData?{}:{'Content-Type':'application/json'}),...(options.method?{'X-Mural-Token':AppSettings.token()}:{})}});const result=await response.json().catch(()=>({error:'Não foi possível concluir a operação. Tente novamente.'}));if(!response.ok)throw Error(result.error||'Não foi possível carregar os indicadores.');return result;}
 async function load(){
  $('dashboard-refresh').disabled=true;
  try{const result=await api();$('dashboard-source').textContent=result.source?.type==='excel-bi'?`Fonte: ${result.source.filename} · Aba ${result.source.sheet}`:'';const link=$('dashboard-source-link');link.hidden=!result.image_url;if(result.image_url)link.href=result.image_url;if(result.dashboard){data=result.dashboard;updated=result.updated_at;$('dashboard-status').textContent='Dados compartilhados · Publicados em '+new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(updated));}else{$('dashboard-status').textContent='Valores do print de referência. Importe o Excel do BI para atualizar os indicadores.';}render();}
  catch(error){$('dashboard-status').textContent=error.message+(updated?' Exibindo a última versão carregada.':' Exibindo os valores transcritos do print, ainda sem confirmação no Supabase.');render();}
  finally{$('dashboard-refresh').disabled=false;}
 }
 $('dashboard-region').onchange=render;$('dashboard-sort').onchange=render;
 $('dashboard-refresh').onclick=load;
 $('dashboard-file').onchange=()=>{discard();$('dashboard-feedback').textContent='';};
 $('dashboard-reset').onclick=()=>{discard();$('dashboard-form').reset();$('dashboard-feedback').textContent='Leitura descartada. Os indicadores publicados foram preservados.';};
 $('dashboard-form').onsubmit=async event=>{
  event.preventDefault();const button=event.target.querySelector('[type=submit]'),file=$('dashboard-file').files[0];discard();
  if(!file||file.size>3000000){$('dashboard-feedback').textContent='Selecione o Excel do BI (.xlsx) de até 3 MB.';return;}
  button.disabled=true;$('dashboard-file').disabled=true;$('dashboard-feedback').textContent='Importando os indicadores do Excel… Aguarde.';
  try{await AppSettings.ready();if(!AppSettings.hasAccess())throw Error('Aplique sua chave de edição em Configurações.');const form=new FormData();form.append('file',file);pending=await api({method:'POST',body:form},'/api/mural/dashboard/import-excel');
   $('dashboard-import-source').textContent=`Arquivo: ${pending.source.filename} · Aba: ${pending.source.sheet}`;for(const row of pending.dashboard.rows){const tr=node('tr');tr.append(node('th',row.region));fields.forEach((field,i)=>tr.append(node('td',format(row[field],i))));$('dashboard-editor').append(tr);}
   $('dashboard-review').hidden=false;$('dashboard-feedback').textContent='Confira os valores importados do Excel do BI. Os indicadores atuais só serão substituídos ao publicar.';
  }catch(error){$('dashboard-feedback').textContent=error.message+' Os indicadores atuais foram preservados.';}finally{button.disabled=false;$('dashboard-file').disabled=false;}
 };
 $('dashboard-publish').onclick=async()=>{
  if(!pending)return;const button=$('dashboard-publish');button.disabled=true;$('dashboard-reset').disabled=true;$('dashboard-file').disabled=true;$('dashboard-form').querySelector('button').disabled=true;
  try{await api({method:'POST',body:JSON.stringify({proof:pending.proof,image:pending.image})});discard();$('dashboard-form').reset();$('dashboard-feedback').textContent='Indicadores do Excel publicados para todos os usuários.';await load();}
  catch(error){$('dashboard-feedback').textContent=error.message;}
  finally{button.disabled=false;$('dashboard-reset').disabled=false;$('dashboard-file').disabled=false;$('dashboard-form').querySelector('button').disabled=false;}
 };
 $('dashboard-export').onclick=()=>{const rows=[['Regional',...labels],...visible().map(row=>[row.region,...fields.map((field,i)=>format(row[field],i))])];const csv='\uFEFF'+rows.map(row=>row.map(value=>'"'+value.replaceAll('"','""')+'"').join(';')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=node('a');a.href=url;a.download='indicadores-manutencao.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 window.addEventListener('settings:updated',load);
 render();load();
})();
