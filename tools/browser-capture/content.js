// Only our exact Ark capture page is matched; passwords and SSH keys never enter this script.
document.documentElement.dataset.arkCapture = 'ready';
chrome.runtime.sendMessage({action:'ping'}).then(result=>{
 document.documentElement.dataset.arkCaptureHelper=result.ok?'ready':'missing';
 document.documentElement.dataset.arkCaptureHelperMessage=result.error||'';
}).catch(()=>{document.documentElement.dataset.arkCaptureHelper='missing';});
const delivered = new Map();
document.addEventListener('click', async event => {
  const existing=event.target.closest('button[data-existing-id]');
  if(existing&&event.isTrusted){
    const output=existing.parentElement.querySelector('[role=status]');
    try{
      const result=await chrome.runtime.sendMessage({action:'existing',id:existing.dataset.existingId});
      if(result.error)throw Error(result.error);
      output.replaceChildren();
      if(!result.files?.length){output.textContent='No matching completed download was found in this browser. Open the publisher and download its PDF again.';return;}
      output.append('Choose the downloaded file to verify: ');
      for(const file of result.files){const choose=document.createElement('button');choose.type='button';choose.textContent=file.name+(file.date?' — '+new Date(file.date).toLocaleString():'');choose.onclick=async()=>{choose.disabled=true;try{const answer=await chrome.runtime.sendMessage({action:'adopt',id:existing.dataset.existingId,download_id:file.id,expected_sha256:existing.dataset.expectedHash});output.textContent=answer.error||'Selected download is being verified and imported.';}catch(e){output.textContent='Capture unavailable: '+e.message;}};output.append(choose);}
    }catch(e){output.textContent='Could not use the existing download: '+e.message;}
    return;
  }
  if (event.target.closest('#check-updates') && event.isTrusted) {
    const button=event.target.closest('#check-updates');button.disabled=true;
    try { await chrome.runtime.sendMessage({action:'check_updates'}); }
    finally {button.disabled=false;document.dispatchEvent(new Event('ark-capture-refresh'));}
    return;
  }
  const publisher=event.target.closest('a[data-arm-id]');
  if (publisher && event.isTrusted) {
    event.preventDefault();
    const tab=window.open('about:blank','_blank');if(tab)tab.opener=null;
    let result;try{result=await chrome.runtime.sendMessage({action:'arm',id:publisher.dataset.armId,url:publisher.href,expected_sha256:publisher.dataset.expectedHash});}catch(e){result={error:e.message};}
    const status=publisher.closest('section,li')?.querySelector('[data-capture-link-status],[role=status]');
    if(status){status.dataset.active='true';status.textContent=result.error?'Publisher opened, but capture is unavailable: '+result.error:'Browser capture armed. Download this PDF within ten minutes; it will be verified and imported.';}
    if(tab)tab.location.href=publisher.href;else if(status)status.textContent+=' Allow the publisher tab to open, or follow the link again.';
    return;
  }
  if (event.target.closest('#retry-capture') && event.isTrusted) {
    const output=document.querySelector('#update-status');
    try{const result=await chrome.runtime.sendMessage({action:'retry'});if(output)output.textContent=result.error||result.message;}
    catch(e){if(output)output.textContent=e.message;}
    return;
  }
  const button = event.target.closest('button[data-capture-id]');
  if (!button || !event.isTrusted) return;
  button.disabled = true;
  const status = button.parentElement.querySelector('[role=status]');
  try {
    const result = await chrome.runtime.sendMessage({action:'start', id:button.dataset.captureId,expected_sha256:button.dataset.expectedHash});
    status.textContent = result.error || 'Downloading in Chrome; the completed file will be imported automatically.';
  } catch (e) { status.textContent = e.message; button.disabled = false; }
});
async function refresh() {
  try {
    const result = await chrome.runtime.sendMessage({action:'status'});
    for(const link of document.querySelectorAll('a[data-arm-id]')){const row=result[link.dataset.armId],output=link.closest('li')?.querySelector('[data-capture-link-status]');if(row&&output){output.dataset.active='true';output.textContent=row.message;if(row.state==='installed'&&delivered.get(link.dataset.armId)!==row.message){delivered.set(link.dataset.armId,row.message);document.dispatchEvent(new Event('ark-capture-refresh'));}}}
    const updates=result.__updates__;
    if(updates && document.querySelector('#update-status'))document.querySelector('#update-status').textContent=updates.message;
    for (const button of document.querySelectorAll('button[data-capture-id]')) {
      const row = result[button.dataset.captureId];
      if (!row) continue;
      button.parentElement.querySelector('[role=status]').textContent = row.message;
      button.disabled = ['downloading','importing'].includes(row.state) || row.state==='installed' && !button.dataset.expectedHash;
      if(row.state==='installed' && delivered.get(button.dataset.captureId)!==row.message) {
        delivered.set(button.dataset.captureId,row.message);document.dispatchEvent(new Event('ark-capture-refresh'));
      }
    }
  } catch (_) { /* extension reload; refresh the page to reconnect */ }
}
refresh(); setInterval(refresh, 1500);
