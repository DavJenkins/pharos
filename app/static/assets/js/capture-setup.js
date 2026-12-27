"use strict";
function captureConnectionState(extension,helper,message=''){
 if(!extension)return {state:'extension',title:'Connect this browser first',message:'Use Chrome on Windows, or Chromium on the Ark. The extension must be enabled in this same browser and profile; installing it in Chrome does not connect an embedded browser or another device.'};
 if(!helper)return {state:'checking',title:'Extension found — checking Ark access',message:'Waiting for the helper to verify access. If this does not finish, choose Check connection.'};
 if(helper==='ready')return {state:'connected',title:'Connected — ready to capture',message:'Open the selected publisher, download its PDF, and return here to see the verification result. A matching copy completes the check; changed bytes require your review.'};
 if(/bad marshal data|Python cache corruption/i.test(message))return {state:'ark-error',title:'Capture service needs attention',message:'The helper reported damaged Python cache data. Read Connection details and check the Ark System warning and repair guide. Reinstalling the browser extension will not repair this error.'};
 if(/Cannot reach the paired Ark|Permission denied|Host key verification|Unapproved Ark destination|config\.json|ssh/i.test(message))return {state:'pairing',title:'Extension found — Ark connection needs attention',message:'The helper answered, but could not reach its paired Ark. Check the saved Ark address and existing SSH authorization using the pairing instructions. Reinstalling the extension will not grant access.'};
 return {state:'helper',title:'Extension found — helper unavailable',message:'Install or repair the helper on this computer, then choose Check connection. If it is already installed, read Connection details below before reinstalling.'};
}
(() => {
 let timedOut=false;
 const connected=()=>document.documentElement.dataset.arkCapture==='ready'&&document.documentElement.dataset.arkCaptureHelper==='ready';
 function update(){
  const data=document.documentElement.dataset,model=captureConnectionState(data.arkCapture==='ready',data.arkCaptureHelper||(timedOut?'timed-out':undefined),data.arkCaptureHelperMessage||'');
  const box=document.getElementById('connection');box.dataset.state=model.state==='connected'?'connected':'disconnected';
  const title=document.createElement('strong'),description=document.createElement('p');title.textContent=model.title;description.textContent=model.message;box.replaceChildren(title,description);
  const steps=document.getElementById('setup-steps');steps.replaceChildren();
  if(['extension','helper'].includes(model.state)){
   const heading=document.createElement('h3');heading.textContent='Windows setup';steps.append(heading);
   const download=document.createElement('a');download.className='capture-install';download.href='/assets/downloads/dataark-capture-setup.cmd';download.download='dataark-capture-setup.cmd';download.textContent='Install capture tools for Windows';steps.append(download);
   const instructions=document.createElement('ol');
   const instructionsText=['Run the setup download. It expands its files automatically. Python 3.9+ and Windows OpenSSH Client are required.','New pairing only: enter '+location.hostname+' when asked for the Ark address. Existing pairing is kept.',model.state==='extension'?'In Chrome, open chrome://extensions. Enable Developer mode, choose Load unpacked, and select %LOCALAPPDATA%\\DEJSoftware\\DataArkCapture.':'Keep the existing extension enabled; repairing the helper does not require removing it.','Return to this page in the same Chrome profile and choose Check connection.'];
   for(const text of instructionsText){const row=document.createElement('li');row.textContent=text;instructions.append(row);}steps.append(instructions);
   if(model.state==='extension'){
    const copy=document.createElement('button');copy.type='button';copy.textContent='Copy extension folder';
    copy.onclick=async()=>{const path='%LOCALAPPDATA%\\DEJSoftware\\DataArkCapture';try{if(window.isSecureContext&&navigator.clipboard){await navigator.clipboard.writeText(path);}else{const field=document.createElement('textarea');field.value=path;document.body.append(field);field.select();try{if(!document.execCommand('copy'))throw Error();}finally{field.remove();}}copy.textContent='Folder copied';}catch(_){copy.textContent=path;}};steps.append(copy);
   }
   const pi=document.createElement('h3');pi.textContent='Using the Ark’s own desktop?';const text=document.createElement('p');text.textContent='Use Chromium. Capture is included on configured installations; fully quit and reopen Chromium if the extension is not detected. The local installation and repair command is in the setup guide below.';steps.append(pi,text);
  }
  if(model.state==='pairing'){
   const p=document.createElement('p');p.textContent='This page is using '+location.hostname+'. The helper must use an approved reachable address for this same Ark. Check the setup guide’s Pairing and prerequisites section; it includes the read-only SSH test and where to find config.json.';steps.append(p);
  }
  document.getElementById('capture-connection-detail').textContent=(data.arkCaptureHelperMessage||'No helper error has been reported.')+' Current address: '+location.origin+'.';
  const next=document.getElementById('capture-continue');next.hidden=model.state!=='connected';next.href=document.getElementById('selected-capture-reference')?'#selected-capture-reference':'#items';next.onclick=event=>{event.preventDefault();const target=document.getElementById('selected-capture-reference')||document.getElementById('items');target?.scrollIntoView({block:'start'});target?.focus({preventScroll:true});};
  for(const button of document.querySelectorAll('[data-capture-id],[data-existing-id],#retry-capture,#check-updates')){
   if(!connected()){if(!button.dataset.connectionDisabled){button.dataset.connectionWasDisabled=String(button.disabled);button.dataset.connectionDisabled='true';}button.disabled=true;button.title='Connect browser capture above first.';}
   else if(button.dataset.connectionDisabled){button.disabled=button.dataset.connectionWasDisabled==='true';delete button.dataset.connectionDisabled;delete button.dataset.connectionWasDisabled;button.removeAttribute('title');}
  }
 }
 document.getElementById('check-capture-connection').onclick=()=>location.reload();
 document.addEventListener('click',event=>{if(!connected()&&event.target.closest('[data-capture-id],[data-existing-id],#retry-capture,#check-updates')){event.preventDefault();event.stopImmediatePropagation();document.getElementById('capture-setup').scrollIntoView({block:'start'});}},true);
 new MutationObserver(update).observe(document.documentElement,{attributes:true,attributeFilter:['data-ark-capture','data-ark-capture-helper','data-ark-capture-helper-message']});
 new MutationObserver(records=>{if(!connected())for(const {target} of records){if(target.matches('[data-capture-id],[data-existing-id],#retry-capture,#check-updates')&&!target.disabled)target.disabled=true;}}).observe(document.querySelector('main'),{subtree:true,attributes:true,attributeFilter:['disabled']});
 window.ArkCaptureSetup={update,connected};setTimeout(update,1000);setTimeout(()=>{timedOut=true;update();},20000);
})();
