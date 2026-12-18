(() => {
  'use strict';
  const originalBundle = '<!doctype html>\n' + document.documentElement.outerHTML;
  const files = JSON.parse(document.getElementById('offline-file-data').textContent);
  const reader = document.getElementById('offline-reader');
  const frame = document.getElementById('offline-reader-frame');
  const imageDialog = document.getElementById('offline-image-dialog');
  const viewer = document.getElementById('offline-image');
  const viewport = document.getElementById('offline-image-viewport');
  const slider = document.getElementById('offline-zoom');
  const status = document.getElementById('offline-package-status');
  const decoder = new TextDecoder('utf-8');
  const decoded = new Map();
  let activeFile = null;
  let activeImage = null;
  let readerToken = '';
  let fitScale = 1;
  let returnFocus = null;
  let readerSequence = 0;
  const byId = id => document.getElementById(id);
  const safe = s => String(s || '').replace(/[<>:"/\\|?*\x00-\x1f]/g,'_').slice(0,120);
  const escapeHTML = s => String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function bytes(id) {
    if (!files[id]) throw new Error('资料未内嵌');
    if (!decoded.has(id)) {
      const data = files[id].data_ref ? byId(files[id].data_ref).textContent.trim() : files[id].data;
      const value = atob(data);
      decoded.set(id,Uint8Array.from(value,c=>c.charCodeAt(0)));
    }
    return decoded.get(id);
  }
  function save(blob,name) {
    const url=URL.createObjectURL(blob),a=document.createElement('a');
    a.href=url;a.download=safe(name);document.body.append(a);a.click();a.remove();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function saveFile(id) {
    const r=files[id];if(!r)return;
    save(new Blob([bytes(id)],{type:r.mime}),r.name);
    status.textContent='已发起下载：'+r.name;
  }
  function saveBundle(start) {
    const doc=new DOMParser().parseFromString(originalBundle,'text/html');
    if(start)doc.body.dataset.offlineStart=start;else delete doc.body.dataset.offlineStart;
    const title=start&&files[start] ? safe(files[start].name.replace(/\.html?$/i,''))+'_随包离线阅读.html' : (document.body.dataset.offlineDownloadName || 'Amazon新品推广方案_离线版.html');
    save(new Blob(['<!doctype html>\n'+doc.documentElement.outerHTML],{type:'text/html;charset=utf-8'}),title);
  }
  function goMain(fragment) {
    if(reader.open)reader.close();
    const node=document.getElementById(fragment || 'modules');
    if(!node)return;
    for(let p=node.parentElement;p;p=p.parentElement)if(p.tagName==='DETAILS')p.open=true;
    node.scrollIntoView({behavior:'smooth',block:'start'});
  }
  function imageData(src) {
    if(!/^data:image\//i.test(src))throw new Error('未内嵌的图片');
    const comma=src.indexOf(','),header=src.slice(0,comma),value=src.slice(comma+1);
    return {mime:header.slice(5).split(';')[0],value:/;base64/i.test(header)?Uint8Array.from(atob(value),c=>c.charCodeAt(0)):new TextEncoder().encode(decodeURIComponent(value))};
  }
  function zoom(percent) {
    if(!activeImage)return;
    const value=Math.min(800,Math.max(25,percent));slider.value=String(value);
    viewer.style.width=Math.max(1,Math.round(activeImage.width*fitScale*value/100))+'px';
    byId('offline-zoom-value').textContent=Math.round(value)+'%（适屏基准）';
  }
  function openImage(src,title,name) {
    if(!/^data:image\//i.test(src))return;
    returnFocus=document.activeElement;
    viewer.onload=()=>{
      activeImage.width=viewer.naturalWidth;activeImage.height=viewer.naturalHeight;
      fitScale=Math.min(1,Math.max(1,viewport.clientWidth-24)/activeImage.width,Math.max(1,viewport.clientHeight-24)/activeImage.height);
      byId('offline-image-info').textContent='原始图片 '+activeImage.width+' × '+activeImage.height+' 像素 · 使用缩放后可在画面内滚动查看';
      zoom(100);viewport.scrollTo(0,0);
    };
    activeImage={src,title:title||'图片',name:name||null,width:1,height:1};
    byId('offline-image-title').textContent=activeImage.title;
    if(!imageDialog.open)imageDialog.showModal();
    viewer.src=src;viewer.alt=activeImage.title;byId('offline-image-close').focus();
  }
  function downloadImage() {
    if(!activeImage)return;
    const raw=imageData(activeImage.src),ext=raw.mime==='image/jpeg'?'.jpg':raw.mime==='image/svg+xml'?'.svg':'.'+raw.mime.split('/')[1];
    save(new Blob([raw.value],{type:raw.mime}),activeImage.name||safe(activeImage.title)+ext);
  }
  function childBridge(token,fragment) {
    if(window.parent===window)return;
    const send=(action,extra)=>parent.postMessage(Object.assign({offlinePackage:token,action},extra||{}),'*');
    document.addEventListener('click',event=>{
      const target=event.target;
      const a=target.closest&&target.closest('a');
      if(a&&a.dataset.offlineFile){event.preventDefault();event.stopImmediatePropagation();send('open',{id:a.dataset.offlineFile,fragment:a.dataset.offlineFragment||''});return;}
      if(a&&a.hasAttribute('data-offline-main')){event.preventDefault();event.stopImmediatePropagation();send('main',{fragment:a.dataset.offlineMain});return;}
      if(target.tagName==='IMG'&&target.src.startsWith('data:image/')){
        event.preventDefault();event.stopImmediatePropagation();send('image',{src:target.src,title:target.alt||document.title});
      }
    },true);
    document.addEventListener('keydown',event=>{
      if(event.key==='Escape'&&!document.querySelector('dialog[open]')){event.preventDefault();send('close');}
    });
    function reveal(){
      if(!fragment)return;
      let node;try{node=document.getElementById(decodeURIComponent(fragment));}catch(_){return;}
      if(!node)return;
      for(let p=node;p;p=p.parentElement){if(p.tagName==='DETAILS')p.open=true;if(p.hidden)p.hidden=false;}
      requestAnimationFrame(()=>node.scrollIntoView({block:'start'}));
    }
    if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',reveal,{once:true});else reveal();
  }
  function frameHTML(source,fragment) {
    const injection='<script>('+childBridge.toString()+')('+JSON.stringify(readerToken)+','+JSON.stringify(fragment||'').replace(/</g,'\\u003c')+');<\/script>';
    return /<\/body\s*>/i.test(source)?source.replace(/<\/body\s*>/i,injection+'</body>'):source+injection;
  }
  function openFile(id,fragment) {
    const r=files[id];if(!r)return;
    const raw=bytes(id);
    if(r.kind==='image'){openImage('data:'+r.mime+';base64,'+r.data,r.title,r.name);return;}
    const readable=r.kind==='html'||r.mime.startsWith('text/')||r.mime==='application/json';
    if(!readable){saveFile(id);return;}
    returnFocus=document.activeElement;activeFile=id;readerSequence++;
    readerToken=String(readerSequence)+'-'+Math.random().toString(36).slice(2);
    byId('offline-reader-title').textContent=r.title;
    byId('offline-reader-save').hidden=r.kind!=='html';
    byId('offline-reader-download').hidden=r.kind==='html';
    let html=decoder.decode(raw);
    if(r.kind!=='html')html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{font:14px/1.6 system-ui,sans-serif;margin:20px;color:#153c31}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><title>'+escapeHTML(r.name)+'</title><h1>'+escapeHTML(r.name)+'</h1><pre>'+escapeHTML(html)+'</pre></html>';
    frame.srcdoc=frameHTML(html,fragment);
    if(!reader.open)reader.showModal();byId('offline-reader-close').focus();
  }
  window.addEventListener('message',event=>{
    if(event.source!==frame.contentWindow||!event.data||event.data.offlinePackage!==readerToken)return;
    const m=event.data;
    if(m.action==='open'&&files[m.id])openFile(m.id,m.fragment);
    else if(m.action==='main')goMain(m.fragment);
    else if(m.action==='image')openImage(m.src,m.title);
    else if(m.action==='close'){if(imageDialog.open)imageDialog.close();else if(reader.open)reader.close();}
  });
  document.addEventListener('click',event=>{
    const a=event.target.closest&&event.target.closest('a[data-offline-file]');
    if(a){event.preventDefault();openFile(a.dataset.offlineFile,a.dataset.offlineFragment||'');}
  });
  const reportImages=[...document.querySelectorAll('main img')];
  for(const [i,img] of reportImages.entries()){
    if(!img.src.startsWith('data:image/'))continue;
    img.dataset.offlineZoom='1';img.tabIndex=0;img.setAttribute('role','button');img.title='点击放大并下载图片';
    const show=()=>openImage(img.src,img.alt||'报告图片 '+(i+1));
    img.addEventListener('click',show);img.addEventListener('keydown',event=>{if(event.key==='Enter'||event.key===' '){event.preventDefault();show();}});
    const controls=document.createElement('span');controls.className='offline-image-actions';
    const open=document.createElement('button');open.type='button';open.textContent='放大图片';open.addEventListener('click',show);controls.append(open);
    const download=document.createElement('button');download.type='button';download.textContent='下载图片';download.addEventListener('click',()=>{const raw=imageData(img.src);save(new Blob([raw.value],{type:raw.mime}),safe(img.alt||'报告图片_'+(i+1))+(raw.mime==='image/png'?'.png':'.jpg'));});controls.append(download);img.insertAdjacentElement('afterend',controls);
  }
  byId('offline-reader-close').addEventListener('click',()=>reader.close());
  reader.addEventListener('close',()=>{frame.removeAttribute('srcdoc');activeFile=null;readerToken='';if(returnFocus&&returnFocus.focus)returnFocus.focus({preventScroll:true});});
  byId('offline-reader-save').addEventListener('click',()=>saveBundle(activeFile));
  byId('offline-reader-download').addEventListener('click',()=>{if(activeFile)saveFile(activeFile);});
  byId('offline-save-report').addEventListener('click',()=>saveBundle());
  byId('offline-expand-all').addEventListener('click',()=>{document.querySelectorAll('main details').forEach(el=>el.open=true);});
  byId('offline-collapse-all').addEventListener('click',()=>{document.querySelectorAll('main details').forEach(el=>el.open=false);});
  byId('offline-image-download').addEventListener('click',downloadImage);
  byId('offline-image-close').addEventListener('click',()=>imageDialog.close());
  imageDialog.addEventListener('close',()=>{viewer.removeAttribute('src');activeImage=null;if(returnFocus&&returnFocus.focus)returnFocus.focus({preventScroll:true});});
  slider.addEventListener('input',()=>zoom(Number(slider.value)));
  byId('offline-zoom-plus').addEventListener('click',()=>zoom(Number(slider.value)+25));
  byId('offline-zoom-minus').addEventListener('click',()=>zoom(Number(slider.value)-25));
  byId('offline-zoom-fit').addEventListener('click',()=>{zoom(100);viewport.scrollTo(0,0);});
  byId('offline-zoom-native').addEventListener('click',()=>{if(!activeImage)return;viewer.style.width=activeImage.width+'px';byId('offline-zoom-value').textContent='原始像素尺寸';});
  for(const dialog of [reader,imageDialog])dialog.addEventListener('click',event=>{if(event.target!==dialog)return;const rect=dialog.getBoundingClientRect();if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)dialog.close();});
  status.textContent='已内嵌 '+Object.keys(files).length+' 份资料；无需同目录文件夹。';
  if(document.body.dataset.offlineStart&&files[document.body.dataset.offlineStart])openFile(document.body.dataset.offlineStart,'');
})();
