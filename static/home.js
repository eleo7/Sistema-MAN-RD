const $=id=>document.getElementById(id), key='man-rd-home-v1';
let posts=[];
function element(tag,text){const el=document.createElement(tag);if(text)el.textContent=text;return el;}
function safeLink(value){try{const url=new URL(value);return ['https:','http:'].includes(url.protocol)?url.href:null;}catch{return null;}}
function renderReport(){
 const month=new Intl.DateTimeFormat('en-CA',{timeZone:'America/Sao_Paulo',year:'numeric',month:'2-digit'}).formatToParts(new Date());
 const prefix=month.find(p=>p.type==='year').value+'-'+month.find(p=>p.type==='month').value;
 $('report-period').textContent=new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',month:'long',year:'numeric'}).format(new Date());
 try{
 const data=JSON.parse(localStorage.getItem('man-rd-ptp-v1')||'[]');if(!Array.isArray(data))throw Error();
 const rows=data.filter(e=>e && typeof e.day==='string' && e.day.startsWith(prefix));
 $('home-metrics').replaceChildren();
 for(const [label,count] of [['Serviços no mês',rows.length],['Equipes',new Set(rows.map(e=>e.team)).size],['Concluídos',rows.filter(e=>e.execution==='concluido').length],['Validação pendente',rows.filter(e=>e.review==='pendente').length]]){const card=element('div');card.append(element('strong',String(count)),element('span',label));$('home-metrics').append(card);}
 $('report-message').textContent=rows.length?'':'Nenhum serviço cadastrado neste mês. Importe uma planilha ou adicione serviços no cronograma.';
 }catch{$('report-message').textContent='Não foi possível ler o cronograma salvo neste navegador.';}
}
function renderFeed(){
 const feed=$('home-feed');feed.replaceChildren();
 if(!posts.length)feed.append(element('p','Seu mural está vazio. Adicione orientações, links ou prints acima.'));
 posts.forEach((post,index)=>{
 const card=element('article');card.className='card home-section';card.append(element('h2',post.title),element('p',post.text));
 if(safeLink(post.link)){const a=element('a','Abrir link ↗');a.href=safeLink(post.link);a.target='_blank';a.rel='noopener noreferrer';card.append(a);}
 if(typeof post.image==='string' && post.image.startsWith('data:image/jpeg;base64,')){const img=element('img');img.src=post.image;img.alt=post.title;img.loading='lazy';card.append(img);}
 const remove=element('button','Remover conteúdo');remove.className='ptp-button';remove.onclick=()=>{if(!confirm('Remover este conteúdo do mural?'))return;const next=posts.filter((_,i)=>i!==index);try{localStorage.setItem(key,JSON.stringify(next));posts=next;renderFeed();}catch{$('home-feedback').textContent='Não foi possível salvar a alteração.';}};card.append(remove);feed.append(card);
 });
}
async function imageData(file){
 if(!file)return '';
 if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>5*1024*1024)throw Error('Use um print PNG, JPG ou WebP de até 5 MB.');
 const bitmap=await createImageBitmap(file);try{const scale=Math.min(1,1600/Math.max(bitmap.width,bitmap.height));const canvas=document.createElement('canvas');canvas.width=Math.round(bitmap.width*scale);canvas.height=Math.round(bitmap.height*scale);const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);return canvas.toDataURL('image/jpeg',0.85);}finally{bitmap.close();}
}
$('content-form').onsubmit=async event=>{
 event.preventDefault();const button=event.target.querySelector('button');button.disabled=true;
 try{const title=$('content-title').value.trim(),link=$('content-link').value.trim();if(!title)throw Error('Informe o título.');if(link&&!safeLink(link))throw Error('Use um link HTTP ou HTTPS.');const post={title,text:$('content-text').value.trim(),link,image:await imageData($('content-image').files[0])};const next=[post,...posts];localStorage.setItem(key,JSON.stringify(next));posts=next;renderFeed();event.target.reset();$('home-feedback').textContent='Conteúdo adicionado ao mural.';}catch(error){$('home-feedback').textContent=error.name==='QuotaExceededError'?'Espaço insuficiente. Remova prints antigos e tente novamente.':error.message;}finally{button.disabled=false;}
};
try{const stored=JSON.parse(localStorage.getItem(key)||'[]');if(!Array.isArray(stored))throw Error();posts=stored.filter(p=>p&&typeof p.title==='string');}catch{$('home-feedback').textContent='Não foi possível ler o mural salvo.';}
renderReport();renderFeed();window.addEventListener('storage',()=>renderReport());
