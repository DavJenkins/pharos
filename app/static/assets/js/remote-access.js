"use strict";
(() => {
 const endpoint='/api/system/remote-access';let popup,authorization=null,timer=null,indicatorBusy=false,generation=0;
 async function request(path='',options={}){
  const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),30000);
  try{const response=await fetch(endpoint+path,{cache:'no-store',...options,signal:controller.signal});CaretakerAuth.rejected(response);const data=await response.json();if(!response.ok)throw Error(data.detail||'Remote access is unavailable.');return data;}finally{clearTimeout(timeout);}
 }
 function clear(){generation++;clearTimeout(timer);timer=null;authorization=null;if(popup){popup.querySelector('#remote-login').hidden=true;popup.querySelector('#remote-login').removeAttribute('href');}}
 function notice(text,error=false){const node=popup.querySelector('#remote-message');node.textContent=text;node.className='ark-dialog-notice'+(error?' error':'');}
 async function refresh(){
  if(!popup?.open||!authorization)return;
  const currentGeneration=generation;
  try{
   const data=await request('',{headers:{Authorization:authorization}});
   if(!popup.open||!authorization||generation!==currentGeneration)return;
   const labels={connected:'Connected',offline:'Enabled, but not currently online',off:'Off',needs_login:'Waiting for Tailscale sign-in',needs_approval:'Waiting for device approval'};
   popup.querySelector('#remote-state').textContent=labels[data.state]||'Status unknown';
   const address=popup.querySelector('#remote-address');address.hidden=!data.url;address.textContent=data.url||'';if(data.url)address.href=data.url;else address.removeAttribute('href');
   popup.querySelector('#remote-expiry').textContent=data.key_expiry?'Device key expires '+new Date(data.key_expiry).toLocaleDateString()+'.':'';
   const login=popup.querySelector('#remote-login');login.hidden=!data.login_url;if(data.login_url)login.href=data.login_url;else login.removeAttribute('href');
   const working=!!data.phase&&!['failed','complete','needs_login'].includes(data.phase);
   popup.querySelector('#remote-connect').hidden=data.state==='connected';popup.querySelector('#remote-connect').textContent=data.installed?'Connect Tailscale':'Install and connect Tailscale';
   popup.querySelector('#remote-disconnect').hidden=!['connected','offline'].includes(data.state);popup.querySelector('#remote-remove').hidden=!data.installed;
   for(const button of popup.querySelectorAll('[data-operation]'))button.disabled=working;
   notice(data.message||(data.login_url?'Sign in to your own Tailscale account using the link below.':data.state==='needs_approval'?'Approve this Data Ark in your Tailscale console.':data.state==='connected'?'Available to devices authorized in your Tailscale network.':'Remote access is optional. Local browsing and the hotspot still work.'),data.phase==='failed');
  }catch(error){notice(error.name==='AbortError'?'No status received. Check the connection before trying again.':error.message,true);}
  finally{if(popup?.open&&authorization)timer=setTimeout(refresh,5000);}
 }
 async function change(operation){
  const confirmation=popup.querySelector('#remote-confirmation');
  confirmation.hidden=false;confirmation.querySelector('p').textContent=operation==='connect'?'Connect this Data Ark to your own Tailscale account. If needed, Tailscale will be installed from its official repository. Internet access is required. This does not share the home network.':operation==='disconnect'?'Disconnect remote access? Anyone using Tailscale to reach this Data Ark will lose their connection. Local access remains available.':'Remove this Data Ark’s Tailscale enrollment? Remote users will lose access. Reconnecting requires signing in again; remove the retired device from your Tailscale console as well.';
  const confirm=confirmation.querySelector('button');confirm.textContent=operation==='connect'?'Connect':operation==='disconnect'?'Disconnect':'Remove enrollment';
  confirm.onclick=async()=>{
   confirm.disabled=true;clearTimeout(timer);
   try{await request('',{method:'POST',headers:{Authorization:authorization,'Content-Type':'application/json'},body:JSON.stringify({operation,confirmed:true})});confirmation.hidden=true;notice(operation==='connect'?'Connection request queued. Preparing Tailscale…':'Remote-access change queued. Disconnection takes effect after a short delay.');timer=setTimeout(refresh,2000);setTimeout(refreshIndicator,4500);}
   catch(error){notice(error.message,true);}finally{confirm.disabled=false;}
  };
 }
 async function open(){
  if(!popup){
   popup=document.createElement('dialog');popup.id='ark-remote-access-dialog';popup.className='ark-dialog-layout';popup.setAttribute('aria-labelledby','remote-heading');
   popup.innerHTML='<header class="ark-dialog-header"><h2 id="remote-heading">Remote access</h2></header><div class="ark-dialog-body"><p>Private access through Tailscale, using your own account. Local use needs no account.</p><p><strong id="remote-state">Checking…</strong></p><p><a id="remote-address" target="_blank" rel="noopener noreferrer" hidden></a></p><p id="remote-expiry"></p><p id="remote-message" role="status" aria-live="polite"></p><p><a id="remote-login" target="_blank" rel="noopener noreferrer" hidden>Sign in to Tailscale ↗</a></p><div class="status-dialog-actions" style="display:flex;flex-wrap:wrap;gap:.75rem"><button id="remote-connect" type="button" data-operation="connect" hidden>Connect Tailscale</button><button id="remote-disconnect" type="button" data-operation="disconnect" hidden>Disconnect</button><button id="remote-remove" type="button" data-operation="remove" hidden>Remove enrollment…</button></div><section id="remote-confirmation" class="ark-dialog-notice" hidden><p></p><button type="button">Confirm</button> <button id="remote-cancel" type="button">Cancel</button></section><p><small>No exit node or home-network routing is enabled. Review Tailscale permissions before inviting other people.</small></p></div><footer class="ark-dialog-footer"><button id="remote-refresh" type="button">Refresh</button><button id="remote-close" type="button">Close</button></footer>';
   document.body.append(popup);popup.addEventListener('close',()=>{if(!popup.open)clear();});popup.querySelector('#remote-close').onclick=()=>{clear();popup.close();};popup.querySelector('#remote-cancel').onclick=()=>popup.querySelector('#remote-confirmation').hidden=true;popup.querySelector('#remote-refresh').onclick=()=>{clearTimeout(timer);refresh();};for(const button of popup.querySelectorAll('[data-operation]'))button.onclick=()=>change(button.dataset.operation);
  }
  if(popup.open)return;
  popup.querySelector('#remote-state').textContent='Caretaker authorization required';popup.querySelector('#remote-confirmation').hidden=true;popup.showModal();
  try{authorization=await CaretakerAuth.authorization('Manage private remote access to this Data Ark.');await refresh();}catch(error){notice(error.message,true);}
 }
 let capabilityValue=null,capabilityRequest=null;
 function capability(){if(!capabilityRequest)capabilityRequest=fetch(endpoint+'/capability',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(v=>capabilityValue=v.available===true).catch(()=>{capabilityRequest=null;return capabilityValue;});return capabilityRequest;}
 let icon;
 async function refreshIndicator(){
  if(indicatorBusy||document.hidden)return;indicatorBusy=true;
  try{const r=await fetch(endpoint+'/indicator',{cache:'no-store',signal:AbortSignal.timeout(10000)});if(!r.ok)throw Error();const state=await r.json();
   const parent=document.querySelector('.ark-connection-line');if(!parent)return;
   if(!icon){icon=document.createElement('button');icon.id='remote-access-indicator';icon.type='button';icon.setAttribute('aria-haspopup','dialog');icon.innerHTML='<img src="/assets/vendor/tailscale/icon.svg" width="20" height="20" alt="" aria-hidden="true">';icon.className='connection-indicator';icon.style.cssText='display:inline-flex';icon.onclick=open;parent.append(icon);}
   icon.hidden=!state.enabled;icon.style.display=state.enabled?'inline-flex':'none';icon.dataset.state=state.state;const ok=state.state==='connected';icon.style.color=ok?'inherit':'#a96600';icon.title=ok?'Tailscale remote access connected':'Tailscale remote access needs attention';icon.setAttribute('aria-label',icon.title);
  }catch{if(icon&&!icon.hidden){icon.dataset.state='unknown';icon.style.color='#a96600';icon.title='Remote-access status unavailable';icon.setAttribute('aria-label',icon.title);}}
  finally{indicatorBusy=false;}
 }
 window.addEventListener('caretaker-auth-changed',()=>{if(!CaretakerAuth.isRemembered()){clear();if(popup?.open)popup.close();}});
 window.ArkRemoteAccess={open,addControls(parent){const button=document.createElement('button');button.type='button';button.textContent='Remote access…';button.hidden=capabilityValue!==true;button.setAttribute('aria-haspopup','dialog');button.onclick=open;parent.append(button);capability().then(available=>button.hidden=available!==true);}};
 refreshIndicator();setInterval(refreshIndicator,30000);document.addEventListener('visibilitychange',()=>{if(!document.hidden)refreshIndicator();});
})();
