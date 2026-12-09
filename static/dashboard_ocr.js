/* Local Tesseract.js assets: no paid API and no image sent to an OCR provider. */
(() => {
 let library;
 function loadLibrary(){
  if(window.Tesseract)return Promise.resolve();
  if(!library)library=new Promise((resolve,reject)=>{
   const script=document.createElement('script');script.src='/static/vendor/ocr/tesseract.min.js';
   script.onload=resolve;script.onerror=()=>{script.remove();library=null;reject(Error('Não foi possível carregar o leitor gratuito. Confira sua conexão e tente novamente.'));};
   document.head.append(script);
  });
  return library;
 }
 async function read(file,progress){
  let worker,bitmap,timer,finished=false;
  try{
   progress('Carregando o leitor gratuito… Na primeira leitura, isso pode levar alguns instantes.');
   await loadLibrary();
   bitmap=await createImageBitmap(file);
   if(bitmap.width*bitmap.height>16000000)throw Error('Use um print de até 16 megapixels.');
   const scale=Math.min(2,3200/bitmap.width,4000/bitmap.height);
   const canvas=document.createElement('canvas');canvas.width=Math.round(bitmap.width*scale);canvas.height=Math.round(bitmap.height*scale);
   const ctx=canvas.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);
   // Remove long flat chart strokes so bars are not interpreted as letters/digits.
   const pixels=ctx.getImageData(0,0,canvas.width,canvas.height),rgba=pixels.data;
   for(let y=0;y<canvas.height;y++){
    let start=0;
    for(let x=1;x<=canvas.width;x++){
     const a=(y*canvas.width+start)*4,b=(y*canvas.width+x)*4;
     if(x===canvas.width||Math.abs(rgba[a]-rgba[b])+Math.abs(rgba[a+1]-rgba[b+1])+Math.abs(rgba[a+2]-rgba[b+2])>20){
      if(x-start>=Math.round(40*scale))for(let k=start;k<x;k++){const offset=(y*canvas.width+k)*4;rgba[offset]=rgba[offset+1]=rgba[offset+2]=255;}
      start=x;
     }
    }
   }
   ctx.putImageData(pixels,0,0);
   // Bound worker startup as well as recognition, allowing the user to retry.
   const operation=async()=>{
    worker=await Tesseract.createWorker('eng',1,{
     workerPath:'/static/vendor/ocr/worker.min.js',corePath:'/static/vendor/ocr/tesseract-core-lstm.wasm.js',
     langPath:'/static/vendor/ocr',workerBlobURL:false,
     logger:message=>{if(!finished)progress(message.status==='recognizing text'?`Lendo o print no navegador… ${Math.round(message.progress*100)}%`:'Preparando leitor gratuito… Aguarde.');}
    });
    if(finished){await worker.terminate();throw Error('Leitura cancelada.');}
    await worker.setParameters({tessedit_pageseg_mode:'6',preserve_interword_spaces:'1'});
    const result=await worker.recognize(canvas);
    if(!result.data.text.trim()||result.data.confidence<55)throw Error('A imagem não ficou legível. Envie um print mais nítido da tabela completa.');
    return result.data.text;
   };
   return await Promise.race([operation(),new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('A leitura demorou demais. Recorte apenas a tabela e tente novamente.')),120000);})]);
  }catch(error){throw Error(error.message||'Não foi possível ler a imagem neste navegador. Tente um print mais nítido.');}
  finally{finished=true;clearTimeout(timer);bitmap?.close();if(worker)await worker.terminate();}
 }
 window.DashboardOCR={read};
})();
