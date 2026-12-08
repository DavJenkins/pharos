"use strict";
(() => {
 const section=document.createElement('section');section.id='maintenance-overview';
 const heading=document.createElement('h2');heading.textContent='Automatic maintenance';
 const summary=document.createElement('p'),metrics=document.createElement('dl'),incidents=document.createElement('ul');metrics.className='maintenance-metrics';
 const details=document.createElement('details'),legend=document.createElement('summary');legend.textContent='Retention settings';
 const form=document.createElement('form'),fields={};
 const labels={rollback_editions:'Previous rollback editions to retain',map_cache_editions:'Resumable map cache editions',staging_max_age_days:'Completed staging: retain days',reserve_gib:'Minimum storage reserve (GiB)'};
 for(const [key,text] of Object.entries(labels)){
  const label=document.createElement('label'),input=document.createElement('input');
  label.textContent=text;input.type='number';input.min='1';input.max=String({rollback_editions:20,map_cache_editions:10,staging_max_age_days:365,reserve_gib:1024}[key]);input.required=true;
  label.append(input);form.append(label);fields[key]=input;
 }
 const save=document.createElement('button');save.type='submit';save.textContent='Save retention settings';
 const feedback=document.createElement('p');feedback.setAttribute('role','status');
 const note=document.createElement('p');note.textContent='The installed edition is always preserved. Rollback counts apply to maps and callsign databases. Large archives retire their predecessor after verified activation. Registered historical documents and unclassified legacy files are kept. These settings govern recorded rollback copies, completed staging and disposable caches.';
 form.append(note,save,feedback);details.append(legend,form);section.append(heading,summary,metrics,incidents,details);
 document.getElementById('library-status')?.after(section);
 const date=n=>n?new Date(n*1000).toLocaleString():'Not yet recorded';
 const bytes=n=>Number.isFinite(n)?(n/1024**3).toFixed(1)+' GiB':'Not measured';
 let policyLoaded=false;
 async function refresh(){
  try{
   const response=await fetch('/api/library/maintenance',{cache:'no-store'});if(!response.ok)throw new Error();const data=await response.json(),cycle=data.cycle||{},storage=data.storage||{};
   summary.textContent=cycle.state?`Last publisher maintenance pass: ${cycle.state}. ${cycle.succeeded||0} updates completed from ${cycle.attempted||0} attempts.`:'Maintenance outcome has not yet been recorded.';
   if(data.active?.job_state&&['preparing','installing','queued'].includes(data.active.job_state))summary.textContent=`Maintenance running: ${data.active.phase||data.active.asset}. ${Number.isFinite(data.active.percent)?Math.round(data.active.percent)+'%':''}`;
   if(data.policy_error)summary.textContent+=' Retention configuration needs attention: '+data.policy_error;
   metrics.replaceChildren();
   const values=[['Last fully successful publisher pass',date(cycle.last_success_at)],['Last pass finished',date(cycle.completed_at)],['Archive maintenance pass',data.archive_cycle?.state||'Not yet recorded'],['Last successful archive pass',date(data.archive_cycle?.last_success_at)],['Storage measured',date(storage.observed_at)],['Free storage',bytes(storage.free_bytes)],['Reclaimed by maintenance',bytes(storage.reclaimed_bytes)],['Known reclaimable staging and editions',bytes(storage.reclaimable_bytes)]];
   for(const [key,value] of Object.entries(data.temporary_storage||{}))values.push([key.replaceAll('_',' '),bytes(value)]);
   for(const [key,value] of Object.entries(storage.categories||{}))values.push([key.replaceAll('_',' '),bytes(value)]);
   for(const [label,value] of values){const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=label;dd.textContent=value;metrics.append(dt,dd);}
   incidents.replaceChildren();for(const issue of data.incidents||[]){const item=document.createElement('li');item.textContent=`${issue.publisher}: ${issue.cause.replaceAll('_',' ')} â€” ${issue.resources.length} affected resources. ${issue.requires_caretaker?'Caretaker attention required.':issue.next_retry_at?'Retry '+date(issue.next_retry_at)+'.':'Awaiting the next maintenance pass.'}`;const affected=document.createElement('ul'),ids=[];
    for(const resource of issue.resources){const matches=typeof sourceReviewItems!=='undefined'?sourceReviewItems.filter(row=>row.id===resource||row.update?.source_url===resource):[];const names=matches.length?matches:[{id:resource,title:resource}];for(const row of names){const child=document.createElement('li');child.textContent=row.title;affected.append(child);if(/^[a-zA-Z0-9_-]+$/.test(row.id))ids.push(row.id);}}
    const view=document.createElement('details'),caption=document.createElement('summary');caption.textContent='Affected resources';view.append(caption,affected);item.append(view);
    if(ids.length){const link=document.createElement('a');link.href='/library.html?review=failures&assets='+encodeURIComponent([...new Set(ids)].join(','))+'#library-source-changes';link.textContent='Open affected sources';item.append(link);}incidents.append(item);}
   if(!policyLoaded){for(const key of Object.keys(fields))fields[key].value=data.retention[key];policyLoaded=true;}
  }catch{summary.textContent='Maintenance reporting is unavailable; reconnect to retry.';}
 }
 form.addEventListener('submit',async event=>{
  event.preventDefault();if(!form.reportValidity())return;save.disabled=true;
  try{const authorization=await window.CaretakerAuth.authorization('Authorize retention settings. Installed content is preserved.');const retention=Object.fromEntries(Object.entries(fields).map(([key,input])=>[key,Number(input.value)]));const response=await fetch('/api/library/retention',{method:'POST',headers:{'Content-Type':'application/json',Authorization:authorization},body:JSON.stringify(retention)});const result=await response.json();if(!response.ok)throw new Error(result.detail||'Unable to save retention settings');feedback.textContent=result.message;}
  catch(error){if(error.name!=='AbortError')feedback.textContent=error.message;}
  finally{save.disabled=false;}
 });
 refresh();setInterval(()=>{if(!document.hidden)refresh();},60000);
})();
