(() => {
 const $=id=>document.getElementById(id);
 const source={reference:'Plano de Manutenção 2026 · Print de referência',rows:[
 ['GYN',96.7,89.8,83.2,13.61],['MET',100,90.7,84.4,15],['MOR',94.4,85.9,75.3,9.21],['RIO',98.4,89.5,76.1,13.44],['IPO',96.9,86.6,75.4,10.39],['MBL',95.6,86.7,70.7,9.54],['URU',100,87.8,78,12.46],['ANA',99.9,84.6,74.9,10.27],['FOR',95.5,86.9,72.4,9.76],['LUZ',99.6,88,68.8,11.38],['EQTL GO',98,87.8,78.2,11.8]
 ].map(([region,completed,efficiency,adherence,efficacy])=>({region,completed,efficiency,adherence,efficacy}))};
 const fields=['completed','efficiency','adherence','efficacy'],labels=['Circuitos concluídos','Eficiência dos circuitos','Aderência da execução','Eficácia PMRD'],targets=[95,88,70];
 let data=structuredClone(source),dirty=false,updated='';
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
 function editor(){
  $('dashboard-label').value=data.reference;$('dashboard-editor').replaceChildren();
  data.rows.forEach((row,r)=>{const tr=node('tr');tr.append(node('th',row.region));fields.forEach((field,i)=>{const td=node('td'),input=node('input');input.type='number';input.min='0';input.max=i===3?'1000':'100';input.step='0.01';input.required=true;input.value=row[field];input.dataset.row=r;input.dataset.field=field;input.setAttribute('aria-label',row.region+' · '+labels[i]);td.append(input);tr.append(td);});$('dashboard-editor').append(tr);});dirty=false;
 }
 async function api(options={}){const response=await fetch('/api/mural/dashboard',{...options,cache:'no-store',headers:{'Content-Type':'application/json',...(options.method?{'X-Mural-Token':AppSettings.token()}:{})}});const result=await response.json();if(!response.ok)throw Error(result.error||'Não foi possível carregar os indicadores.');return result;}
 async function load(){
  $('dashboard-refresh').disabled=true;
  try{const result=await api();if(result.dashboard){data=result.dashboard;updated=result.updated_at;$('dashboard-status').textContent='Dados compartilhados · Publicados em '+new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(updated));}else{$('dashboard-status').textContent='Valores transcritos do print enviado. Revise e publique para confirmar os indicadores.';}render();if(!dirty)editor();}
  catch(error){$('dashboard-status').textContent=error.message+(updated?' Exibindo a última versão carregada.':' Exibindo os valores transcritos do print, ainda sem confirmação no Supabase.');render();}
  finally{$('dashboard-refresh').disabled=false;}
 }
 $('dashboard-region').onchange=render;$('dashboard-sort').onchange=render;
 $('dashboard-refresh').onclick=load;
 $('dashboard-form').addEventListener('input',event=>{dirty=true;});
 $('dashboard-reset').onclick=()=>{if(!dirty||confirm('Descartar as alterações não publicadas?'))editor();};
 $('dashboard-form').onsubmit=async event=>{
  event.preventDefault();const button=event.target.querySelector('[type=submit]');button.disabled=true;
  const next={reference:$('dashboard-label').value.trim(),rows:data.rows.map(row=>({region:row.region}))};
  for(const input of $('dashboard-editor').querySelectorAll('input'))next.rows[Number(input.dataset.row)][input.dataset.field]=Number(input.value);
  try{await api({method:'POST',body:JSON.stringify(next)});data=next;dirty=false;render();editor();$('dashboard-feedback').textContent='Indicadores publicados para todos os usuários.';await load();}catch(error){$('dashboard-feedback').textContent=error.message+' As alterações permanecem no formulário.';}finally{button.disabled=false;}
 };
 $('dashboard-export').onclick=()=>{const rows=[['Regional',...labels],...visible().map(row=>[row.region,...fields.map((field,i)=>format(row[field],i))])];const csv='\uFEFF'+rows.map(row=>row.map(value=>'"'+value.replaceAll('"','""')+'"').join(';')).join('\r\n');const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));const a=node('a');a.href=url;a.download='indicadores-manutencao.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
 window.addEventListener('settings:updated',load);
 render();editor();load();
})();
