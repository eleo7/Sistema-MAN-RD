const $=id=>document.getElementById(id), key='man-rd-home-v1';
let posts=[], localPosts=[], sharedReady=false;
function element(tag,text){const el=document.createElement(tag);if(text)el.textContent=text;return el;}
function safeLink(value){try{const url=new URL(value);return ['https:','http:'].includes(url.protocol)?url.href:null;}catch{return null;}}
async function loadReport(){
 $('refresh-report').disabled=true;
 try{
  const {report}=await muralRequest('/report');
  if(report){
   const url=`/api/mural/${encodeURIComponent(report.id)}/image`;
   $('report-heading').textContent=report.title;
   $('report-description').textContent=report.text || 'Acompanhe os resultados no último relatório publicado.';
   $('report-updated').textContent='Publicado em '+new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(report.created_at));
   $('report-image').onload=()=>{$('report-image').hidden=false;$('report-status').textContent='Clique no print para abrir a imagem ampliada.';};
   $('report-image').onerror=()=>{$('report-image').hidden=true;$('report-status').textContent='Não foi possível carregar o print. Tente atualizar a visualização.';};
   $('report-full').href=url;$('report-full').hidden=false;$('report-image').src=url;
  }else{$('report-image').hidden=true;$('report-full').hidden=true;$('report-updated').textContent='';$('report-status').textContent='Nenhum relatório publicado. Use “Substituir print do relatório” para adicionar o primeiro.';}
 }catch(error){$('report-status').textContent=error.message+' A visualização não foi atualizada.';}
 finally{$('refresh-report').disabled=false;}
}
let reportPreviewUrl;
$('report-file').onchange=()=>{
 if(reportPreviewUrl)URL.revokeObjectURL(reportPreviewUrl);
 const file=$('report-file').files[0];$('report-preview').hidden=!file;
 if(file){reportPreviewUrl=URL.createObjectURL(file);$('report-preview').src=reportPreviewUrl;}
};
$('report-form').onsubmit=async event=>{
 event.preventDefault();const button=event.target.querySelector('button');button.disabled=true;
 try{
  const image=await imageData($('report-file').files[0]);if(!image)throw Error('Selecione o print do relatório.');
  await muralRequest('/report',{method:'POST',body:JSON.stringify({title:$('report-title').value.trim(),text:$('report-text').value.trim(),image}),headers:{'X-Mural-Token':$('report-token').value}});
  $('report-feedback').textContent='Relatório publicado para todos os usuários.';
  $('report-file').value='';$('report-preview').hidden=true;if(reportPreviewUrl)URL.revokeObjectURL(reportPreviewUrl);
  await loadReport();
 }catch(error){$('report-feedback').textContent=error.message;}
 finally{button.disabled=false;}
};
$('refresh-report').onclick=loadReport;
function renderFeed(){
 const feed=$('home-feed');feed.replaceChildren();
 if(!posts.length)feed.append(element('p',sharedReady?'Nenhum conteúdo publicado no mural.':'O mural compartilhado está indisponível.'));
 posts.forEach((post,index)=>{
 const card=element('article');card.className='card home-section';card.append(element('h2',post.title),element('p',post.text));
 if(safeLink(post.link)){const a=element('a','Abrir link ↗');a.href=safeLink(post.link);a.target='_blank';a.rel='noopener noreferrer';card.append(a);}
 if(post.has_image || post.image){const img=element('img');img.src=post.id?`/api/mural/${encodeURIComponent(post.id)}/image`:post.image;img.alt=post.title;img.loading='lazy';card.append(img);}
 if(post.id){const remove=element('button','Remover conteúdo');remove.className='ptp-button';remove.onclick=async()=>{if(!confirm('Remover este conteúdo para todos os usuários?'))return;remove.disabled=true;try{await muralRequest('/'+post.id,{method:'DELETE'});await loadMural();}catch(error){$('home-feedback').textContent=error.message;}finally{remove.disabled=false;}};card.append(remove);}
 feed.append(card);
 });
}
async function imageData(file){
 if(!file)return '';
 if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>5*1024*1024)throw Error('Use um print PNG, JPG ou WebP de até 5 MB.');
 const bitmap=await createImageBitmap(file);try{const scale=Math.min(1,1600/Math.max(bitmap.width,bitmap.height));const canvas=document.createElement('canvas');canvas.width=Math.round(bitmap.width*scale);canvas.height=Math.round(bitmap.height*scale);const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/jpeg',0.85);}finally{bitmap.close();}
}
$('content-form').onsubmit=async event=>{
 event.preventDefault();const button=event.target.querySelector('button');button.disabled=true;
 try{const title=$('content-title').value.trim(),link=$('content-link').value.trim();if(!title)throw Error('Informe o título.');if(link&&!safeLink(link))throw Error('Use um link HTTP ou HTTPS.');const post={title,text:$('content-text').value.trim(),link,image:await imageData($('content-image').files[0])};await muralRequest('',{method:'POST',body:JSON.stringify(post)});event.target.reset();$('home-feedback').textContent='Conteúdo publicado no mural compartilhado.';await loadMural();}catch(error){$('home-feedback').textContent=error.name==='QuotaExceededError'?'Espaço insuficiente. Remova prints antigos e tente novamente.':error.message;}finally{button.disabled=false;}
};

async function muralRequest(path='',options={}){
 const response=await fetch('/api/mural'+path,{...options,cache:'no-store',headers:{'Content-Type':'application/json','X-Mural-Token':$('mural-token').value,...options.headers}});
 if(response.status===204)return;
 const result=await response.json().catch(()=>({error:'Não foi possível acessar o mural.'}));
 if(!response.ok)throw Error(result.error || 'Não foi possível acessar o mural.');
 return result;
}
async function loadMural(){
 $('refresh-mural').disabled=true;
 try{const result=await muralRequest();posts=result.posts;sharedReady=true;$('mural-status').textContent='Mural compartilhado atualizado.';}
 catch(error){sharedReady=false;posts=localPosts;$('mural-status').textContent=error.message+(localPosts.length?' Os conteúdos abaixo são cópias locais, ainda não compartilhadas.':'');}
 finally{renderFeed();$('refresh-mural').disabled=false;}
}
try{const stored=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(stored))throw Error();localPosts=stored.filter(p=>p&&typeof p.title==='string');}catch{$('home-feedback').textContent='Não foi possível ler os conteúdos antigos deste navegador.';}
$('publish-local').hidden=!localPosts.length;
$('publish-local').onclick=async()=>{
 if(!confirm('Publicar os conteúdos antigos deste navegador para todos que acessam o site?'))return;
 $('publish-local').disabled=true;let count=0;
 try{for(const post of localPosts){await muralRequest('',{method:'POST',body:JSON.stringify({title:post.title,text:post.text||'',link:post.link||'',image:post.image||''})});count++;}$('home-feedback').textContent=`${count} conteúdo(s) publicado(s). As cópias locais foram preservadas.`;await loadMural();}
 catch(error){$('home-feedback').textContent=`${count} conteúdo(s) publicado(s). ${error.message} Você pode tentar novamente sem duplicar os já publicados.`;}
 finally{$('publish-local').disabled=false;}
};
$('refresh-mural').onclick=loadMural;
loadReport();loadMural();
