/* Persistent activity, independent of caretaker login and open dialogs. */
(() => {
 const box=document.createElement('section');box.hidden=true;box.className='ark-library-activity';box.setAttribute('aria-label','Library activity');
 const title=document.createElement('strong'),phase=document.createElement('p'),bar=document.createElement('progress'),detail=document.createElement('p'),note=document.createElement('small');
 title.textContent='Library update running';phase.setAttribute('role','status');bar.max=100;bar.setAttribute('aria-label','Current phase progress');
 note.textContent='Browsing remains available. Conflicting changes are temporarily disabled.';box.append(title,phase,bar,detail,note);
 (document.querySelector('.status-bar')||document.querySelector('main')||document.body).prepend(box);
 const style=document.createElement('style');style.textContent='.ark-library-activity{position:sticky;top:.5rem;z-index:10;background:#fff8df;color:#234356;border:2px solid #b59339;border-radius:8px;padding:12px 16px;margin:0 0 16px;box-shadow:0 2px 8px #0002}.ark-library-activity[hidden]{display:none}.ark-library-activity p{margin:.35rem 0}.ark-library-activity progress{width:100%;height:14px;accent-color:#237cb0}.status-bar .ark-library-activity{position:fixed;top:5rem;right:1rem;width:min(320px,calc(100vw - 2rem));box-sizing:border-box;max-width:320px;margin:0}.ark-library-activity small{display:block}';document.head.append(style);
 let busy=true,known=false,last=null,received=0,checking=false,pollTimer;
 function blockButtons(){
  for(const b of document.querySelectorAll('[data-library-mutation],[data-source-settings-asset],.remove-content,.reinstate-content,#download,.publisher-review-actions button')){
   if(b.textContent?.includes('Snooze')||b.textContent?.includes('details')||b.textContent?.includes('Capture'))continue;
   const settings=b.hasAttribute('data-source-settings-asset');
   const conflicts=settings?!!(last?.active_asset_id&&(b.dataset.sourceSettingsAsset===last.active_asset_id||b.dataset.sourceSettingsUrl===last.active_source_url)):busy;
   if(conflicts){if(!b.hasAttribute('data-activity-disabled')){b.dataset.activityDisabled=String(b.disabled);b.dataset.activityTitle=b.title||'';}b.disabled=true;b.title='Wait for the active library update to finish.';}
   else if(b.hasAttribute('data-activity-disabled')){b.disabled=b.dataset.activityDisabled==='true';b.title=b.dataset.activityTitle;delete b.dataset.activityDisabled;delete b.dataset.activityTitle;}
  }
 }
 function render(data){
  const previousActive=!!last?.active||busy;
  known=true;busy=!!data.busy;last=data;received=Date.now();if(previousActive!==(!!data.active||busy))window.dispatchEvent(new CustomEvent('dataark:library-activity-changed',{detail:{active:!!data.active||busy}}));box.hidden=!(data.active??busy);
  const p=data.progress||{},percent=Number.isFinite(p.percent)?Math.max(0,Math.min(100,Math.round(p.percent))):null;
  title.textContent=data.checking?'Checking library updates':'Library update running';note.textContent=data.message||'Browsing and unrelated source settings remain available.';
  const label=(p.phase||'Task details unavailable')+' — '+(data.label||'Library maintenance');if(phase.textContent!==label)phase.textContent=label;
  if(percent===null)bar.removeAttribute('value');else bar.value=percent;
  const elapsed=Number.isFinite(p.started_at)?Math.max(0,Math.floor(Date.now()/1000-p.started_at)):null;
  detail.textContent=(percent===null?(p.indeterminate_reason||'This phase does not report a measurable total.'):(p.unit==='items'?p.units_processed+' of '+p.total_units+' items checked':percent+'% of this phase'))+(elapsed===null?'':' · '+Math.floor(elapsed/60)+' min '+elapsed%60+' sec elapsed');blockButtons();
 }
 async function poll(){if(checking)return;checking=true;try{const r=await fetch('/api/library/activity',{cache:'no-store'});if(!r.ok)throw Error();render(await r.json());}catch(_){busy=true;box.hidden=false;title.textContent='Library status unavailable';phase.textContent='Reconnecting; changes are temporarily disabled.';bar.removeAttribute('value');blockButtons();}finally{checking=false;clearTimeout(pollTimer);pollTimer=setTimeout(poll,(last?.active||busy)?3000:60000);}}
 window.ArkLibraryActivity={refresh(){clearTimeout(pollTimer);return poll();},get busy(){return busy;},get active(){return !!last?.active||busy;},blocked(){if(!known||busy){box.hidden=false;box.scrollIntoView({block:'nearest'});return true;}return false;}};
 new MutationObserver(blockButtons).observe(document.body,{childList:true,subtree:true});
 setInterval(()=>{if(last&&Date.now()-received<12000){title.textContent=last.checking?'Checking library updates':'Library update running';if(last.active??busy){const start=last.progress?.started_at;if(Number.isFinite(start)){const e=Math.max(0,Math.floor(Date.now()/1000-start));detail.textContent=detail.textContent.replace(/ · .* elapsed$/,'')+' · '+Math.floor(e/60)+' min '+e%60+' sec elapsed';}}}blockButtons();},1000);
 document.addEventListener('visibilitychange',()=>{if(!document.hidden){clearTimeout(pollTimer);poll();}});
 poll();
})();
