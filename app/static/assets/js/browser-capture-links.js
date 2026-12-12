"use strict";
// Explicit Publisher clicks arm only a registered reference, never other downloads.
(() => {
 let targetsPromise;const inventories=new Map();
 const targets=()=>targetsPromise||(targetsPromise=fetch('/assets/downloads/capture-targets.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).catch(()=>[]));
 function state(link){
  const output=link.closest('li')?.querySelector('[data-capture-link-status]');if(!output||output.dataset.active)return;
  const extension=document.documentElement.dataset.arkCapture==='ready',helper=document.documentElement.dataset.arkCaptureHelper;
  output.replaceChildren();
  if(extension&&helper==='ready'){output.textContent='Publisher downloads will be captured and verified automatically.';return;}
  output.append(extension&&helper==='missing'?'The capture extension is present, but its desktop helper is unavailable. ':'Automatic browser capture is not connected on this Ark address. ');
  const setup=document.createElement('a');setup.href='/capture.html?asset='+encodeURIComponent(link.dataset.captureAsset)+'#capture-setup';setup.textContent='Connect browser capture';output.append(setup,'. The publisher link still opens normally; its download stays on this computer until capture is connected.');
 }
 async function decorate(link,item){
  link.dataset.captureAsset=item.id;
  const target=(await targets()).find(t=>t.url.split('#')[0]===link.href.split('#')[0]);
  const row=link.closest('li');let output=row?.querySelector('[data-capture-link-status]');
  if(!output){output=document.createElement('p');output.dataset.captureLinkStatus='';output.className='dialog-help';output.setAttribute('role','status');row?.append(output);}
  if(!target){output.textContent='Browser capture is not configured for this reference. Its publisher link opens normally.';return;}
  try{
   if(!inventories.has(target.collection))inventories.set(target.collection,fetch('/library-files/'+target.collection+'/sources.json',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}));
   const record=(await inventories.get(target.collection)).find(r=>r.id===target.id);
   if(record?.status==='installed'&&/^[a-f0-9]{64}$/.test(record.sha256))link.dataset.expectedHash=record.sha256;
   else if(record?.status==='installed')throw Error();
   link.dataset.armId=target.id;state(link);
  }catch{output.textContent='Could not confirm the installed file for browser comparison. Refresh before capturing a replacement.';}
 }
 new MutationObserver(()=>{for(const link of document.querySelectorAll('a[data-arm-id][data-capture-asset]'))state(link);}).observe(document.documentElement,{attributes:true,attributeFilter:['data-ark-capture','data-ark-capture-helper']});
 window.ArkBrowserCapture={decorate};
})();
