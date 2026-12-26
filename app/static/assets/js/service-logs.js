"use strict";
(() => {
 let dialog,authorization=null,busy=false,generation=0,rawText="";
 let capabilityValue=null,capabilityRequest=null;
 function capability(){if(!capabilityRequest)capabilityRequest=fetch('/api/system/logs/capability',{cache:'no-store'}).then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>capabilityValue=data.available===true).catch(()=>{capabilityRequest=null;return capabilityValue;});return capabilityRequest;}
 const services=[['reporting-check','Reporting health check'],['application','Ark application'],['publisher-checks','Publisher checks'],['publisher-updates','Automatic publisher updates'],['archive-updates','Archive updates'],['web-server','Web server'],['software-updates','Software updates']];
 async function load(){
  if(busy)return;busy=true;const epoch=generation;const button=dialog.querySelector('[data-refresh]');button.disabled=true;
  const message=dialog.querySelector('[data-message]'),output=dialog.querySelector('pre');message.textContent='Reading recent logs…';
  try{
   authorization=authorization||await CaretakerAuth.authorization('Read service logs.');
   const query=new URLSearchParams({service:dialog.querySelector('[data-service]').value,window:dialog.querySelector('[data-window]').value});
   const response=await fetch('/api/system/logs?'+query,{cache:'no-store',headers:{Authorization:authorization},signal:AbortSignal.timeout(15000)});CaretakerAuth.rejected(response);
   const data=await response.json();if(!response.ok)throw Error(data.detail||'Logs unavailable');
   if(!dialog.open||!authorization||epoch!==generation)return;
   rawText=data.text||'No entries in this time range.';output.replaceChildren();for(const line of rawText.split('\n')){const row=document.createElement('span');row.style.cssText='display:block;min-height:1em;padding-left:2ch;text-indent:-2ch';row.textContent=line;output.append(row);}message.textContent=(Number.isSafeInteger(data.max_lines)&&data.max_lines>0?'Up to '+data.max_lines.toLocaleString()+' recent journal entries in this time range.':'Recent journal entries in this time range.')+(Number.isSafeInteger(data.max_bytes)&&data.max_bytes>0?' '+(data.max_bytes/(1024*1024)).toLocaleString(undefined,{maximumFractionDigits:2})+' MiB output limit.':'')+(data.truncated?' Output truncated.':'')+(data.redacted?' Sensitive values redacted.':'');
  }catch(error){if(dialog.open&&epoch===generation)message.textContent=error.name==='AbortError'?'Log read timed out. Try a shorter range.':error.message;}
  finally{if(epoch===generation){busy=false;button.disabled=false;}}
 }
 function clear(){rawText='';generation++;busy=false;authorization=null;if(dialog){dialog.querySelector('pre').textContent='';dialog.querySelector('[data-message]').textContent='';}}
 function open(){
  if(!dialog){
   dialog=document.createElement('dialog');dialog.className='ark-dialog-layout';dialog.id='ark-service-logs';dialog.setAttribute('aria-labelledby','service-log-title');
   dialog.innerHTML='<header class="ark-dialog-header"><h2 id="service-log-title">Service logs</h2></header><div class="ark-dialog-body"><div class="service-log-controls"><label>Service <select data-service></select></label><label>Time range <select data-window><option value="15m">Last 15 minutes</option><option value="1h" selected>Last hour</option><option value="today">Today</option><option value="24h">Last 24 hours</option></select></label><button type="button" data-refresh>Refresh</button></div><div class="service-log-options"><label class="service-log-wrap"><input type="checkbox" data-wrap checked><span>Word wrap</span></label><p role="status" data-message></p></div><pre tabindex="0" aria-label="Selected service log" style="max-height:45vh;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;background:#fffdf7;color:#203e54;padding:1rem;border:1px solid #a4b3bd;border-radius:6px"></pre><p><a href="/logs.html#reporting">Reporting incidents and repair instructions</a></p><p><small>Read-only. Review logs before sharing; device and network details may be present.</small></p></div><footer class="ark-dialog-footer"><button type="button" data-copy>Copy</button><button type="button" data-download>Download</button><button type="button" data-close>Close</button></footer>';
   for(const [id,title] of services){const option=document.createElement('option');option.value=id;option.textContent=title;dialog.querySelector('[data-service]').append(option);}
   dialog.querySelector('[data-wrap]').onchange=()=>{const output=dialog.querySelector('pre');const wrap=dialog.querySelector('[data-wrap]').checked;output.style.whiteSpace=wrap?'pre-wrap':'pre';output.style.overflowWrap=wrap?'anywhere':'normal';};dialog.querySelector('[data-refresh]').onclick=load;dialog.querySelector('[data-service]').onchange=load;dialog.querySelector('[data-window]').onchange=load;
   dialog.querySelector('[data-close]').onclick=()=>{clear();dialog.close();};dialog.addEventListener('close',clear);
   dialog.querySelector('[data-copy]').onclick=async()=>{try{await navigator.clipboard.writeText(rawText);dialog.querySelector('[data-message]').textContent='Copied.';}catch{dialog.querySelector('[data-message]').textContent='Select the log text to copy it.';}};
   dialog.querySelector('[data-download]').onclick=()=>{const url=URL.createObjectURL(new Blob([rawText],{type:'text/plain'}));const a=document.createElement('a');a.href=url;a.download='data-ark-'+dialog.querySelector('[data-service]').value+'.log';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
   document.body.append(dialog);
  }
  if(!dialog.open)dialog.showModal();load();
 }
 window.ArkServiceLogs={open,addControls(parent){const button=document.createElement('button');button.type='button';button.textContent='Logs…';button.hidden=capabilityValue!==true;button.onclick=open;parent.append(button);capability().then(available=>button.hidden=available!==true);}};
 window.addEventListener('caretaker-auth-changed',()=>{if(!CaretakerAuth.isRemembered()){clear();if(dialog?.open)dialog.close();}});
})();
