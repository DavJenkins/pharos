/* Public equipment references; caretaker authorization protects changes. */
(() => {
  'use strict';
  const $ = id => document.getElementById('reference-'+id);
  let selectedProduct=null, selectedDocument=null, labelProduct=null;
  const responseEpoch=new WeakMap();
  let accessEpoch=0;
  let token=null, timer=null, snapshot=null, locked=true, viewAuthorization=null, rendered='';
  const say=text => {$('message').textContent=text;};
  const node=(tag,text) => {const e=document.createElement(tag);if(text!==undefined)e.textContent=text;return e;};
  async function request(path='',options={}) {
    const reading=!options.method || options.method==='GET';
    const auth=window.CaretakerAuth.cachedAuthorization() || (reading ? viewAuthorization : await window.CaretakerAuth.authorization('Manage equipment references'));
    const epoch=accessEpoch;
    const response=await fetch('/api/personal-reference'+path,{...options,cache:'no-store',headers:{...(auth?{Authorization:auth}:{}),...options.headers}});
    if(epoch!==accessEpoch)throw new Error('Caretaker access was locked. Unlock to continue.');
    window.CaretakerAuth.rejected(response);
    if(!response.ok){if(response.status===401)clear();let value;try{value=await response.json();}catch(_){value={detail:'The Ark did not return a valid response.'};}throw new Error(value.detail || 'Reference request failed.');}
    responseEpoch.set(response,epoch);
    if(reading)viewAuthorization=auth;
    return response;
  }
  async function readJSON(response){const value=await response.json();if(responseEpoch.get(response)!==accessEpoch)throw new Error('Caretaker access was locked. Unlock to continue.');return value;}
  const json=(path,data) => request(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}).then(readJSON);
  function clear() {
    window.ArkVehicleReferences?.clear();accessEpoch++;locked=true;snapshot=null;token=null;viewAuthorization=null;rendered='';clearTimeout(timer);$('private').hidden=false;$('editing').hidden=true;$('job').hidden=true;
    $('manual-excerpt').textContent='';$('manual-candidates').replaceChildren();for(const id of ['label-equipment','label-message','manual-equipment','manual-message','manual-match-result','manual-discovery-message'])$(id).textContent='';
    if($('public').open)$('public').close();$('public-message').textContent='';
    $('products').replaceChildren();$('config').value='';$('config-file').value='';$('restore-file').value='';$('restore-confirm').checked=false;
    if($('label').open)$('label').close();$('label-form').reset();$('label-text').value='';$('label-model').value='';labelProduct=null;$('equipment-form').reset();$('manual-form').reset();selectedProduct=null;selectedDocument=null;editingProduct=null;if($('manual').open)$('manual').close();$('preview-content').textContent='';if($('preview').open)$('preview').close();
    for(const id of ['lock','check','backup','export-config'])$(id).hidden=true;$('unlock').hidden=false;say('Browse references below. Unlock to make changes.');loadPublic().catch(e=>say(e.message));
  }
  async function download(document,version) {
    const r=await request('/documents/'+encodeURIComponent(document)+(version?'?version='+encodeURIComponent(version):''));
    const url=URL.createObjectURL(await r.blob());const a=node('a');a.href=url;a.download=document+'.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
  }
  function action(label,work) {const b=node('button',label);b.type='button';b.addEventListener('click',()=>work().catch(e=>say(e.message)));return b;}
  function render(data) {
    const signature=JSON.stringify([locked,data.products,data.documents]);
    if(signature!==rendered){
    const inputs=new Map([...$('products').querySelectorAll('input[data-document]')].map(e=>[e.dataset.document,e]));
    const list=$('products');list.replaceChildren();
    for(const product of data.products) {
      const card=node('article');card.append(node('h3',product.title),node('p',[product.category,product.manufacturer,product.model].filter(Boolean).join(' · ')));
      const actions=node('div');actions.className='reference-card-actions';actions.append(action('Edit equipment',async()=>editEquipment(product)),action('Add manual',async()=>openManual(product)),action('Label photo',async()=>openLabel(product)));if(!locked)card.append(actions);
      if(!window.ArkVehicleReferences?.card(product,card) && product.model){const search=node('a','Find manufacturer manuals ↗');search.href='https://www.google.com/search?q='+encodeURIComponent([product.manufacturer,product.model,'manufacturer manual PDF'].filter(Boolean).join(' '));search.target='_blank';search.rel='noopener noreferrer';card.append(search);}
      if(product.identification)card.append(node('p',product.identification));
      const docs=data.documents.filter(d=>d.products.includes(product.id));
      if(!docs.length)card.append(node('p','Documentation pending identification or acquisition.'));
      for(const d of docs) {
        const row=node('div');row.className='reference-doc';row.append(node('strong',d.title));
        row.append(node('p',d.mode==='manual'?'Manual PDF — automatic replacement disabled.':(d.detail || 'Not acquired yet.')));
        if(d.applicability)row.append(node('p',d.applicability));
        if(!locked && d.kind!=='Equipment label photo')row.append(action(d.mode==='managed'?'Change source…':'Replace PDF…',async()=>openManual(product,d)));else if(!locked)row.append(action('Replace label photo',async()=>openLabel(product)));
        if(d.available)row.append(action('Download PDF',()=>download(d.id)));
        if(d.available && !locked)row.append(action('Add to reference library…',async()=>openPublic(d)));
        if(d.source_page){const source=node('a','Manufacturer page ↗');source.href=d.source_page;source.target='_blank';source.rel='noopener noreferrer';row.append(source);}
        if(!locked && d.mode==='manual' && d.kind!=='Equipment label photo') {
          const form=node('div');form.className='reference-upload';const key=product.id+':'+d.id;const file=inputs.get(key)||node('input');file.dataset.document=key;file.type='file';file.accept='application/pdf,.pdf';file.setAttribute('aria-label','Choose PDF for '+d.title);
          form.append(file,action('Save manual PDF',async()=>{if(!file.files[0])throw new Error('Choose a PDF first.');await request('/documents/'+encodeURIComponent(d.id),{method:'POST',headers:{'Content-Type':'application/pdf'},body:file.files[0]});file.value='';say('Manual PDF saved.');await refresh();}));row.append(form);
        }
        if(d.versions?.length>1) {
          const details=node('details');details.append(node('summary','Earlier versions'));
          for(const v of d.versions.filter(v=>v.hash!==d.sha256))details.append(action(new Date(v.acquired*1000).toLocaleString(),()=>download(d.id,v.hash)));
          row.append(details);
        }
        card.append(row);
      }
      list.append(card);
    }
    if(!data.products.length)list.append(node('p','No equipment yet. Add your first appliance below.'));
    rendered=signature;
    }
    const busy=['queued','running'].includes(data.job?.state);
    $('job').hidden=!data.job;$('check').disabled=busy;
    if(data.job){$('job-text').textContent=data.job.message+' — '+data.job.done+' of '+data.job.total;$('progress').max=Math.max(1,data.job.total);$('progress').value=data.job.total?data.job.done:(busy?0:1);}
    return busy;
  }
  async function refresh() {
    clearTimeout(timer);
    if(locked || !viewAuthorization)return;
    try {snapshot=await readJSON(await request());const busy=render(snapshot);timer=setTimeout(refresh,busy?3000:60000);}
    catch(e){say(e.message);}
  }
  async function openPublic(document){
    $('public-message').textContent='Adding this reference to the library…';$('public-progress').hidden=false;$('public').showModal();
    try{
      const preview=await json('/public-preview',{document:document.id,title:document.title});
      const result=await json('/publish-reference',{token:preview.token,confirm_public:true});
      if(result.state==='queued'){
        for(let attempt=0;attempt<90;attempt++){
          await new Promise(resolve=>setTimeout(resolve,3000));if(locked)return;
          const response=await fetch('/api/configuration/status',{cache:'no-store'});if(!response.ok)throw new Error('Unable to check publication. Check Manage Library before retrying.');const state=await response.json();if(locked)return;
          if(state.id!==result.id)throw new Error('Publication status changed. Check Manage Library for the reference.');
          $('public-message').textContent=state.message||'Reference publication is running…';
          if(state.state==='error')throw new Error(state.message||'Publication failed. The saved copy was retained.');
          if(state.state==='ready')break;
          if(attempt===89)throw new Error('Publication is taking longer than expected. Check Manage Library before retrying.');
        }
      }
      if(locked)return;$('public-message').textContent='Reference available in the library. ';const link=node('a','Open reference');link.href=result.url;$('public-message').append(link);await refresh();
    }catch(e){if(!locked)$('public-message').textContent=e.message;}finally{$('public-progress').hidden=true;}
  }
  $('public-close').onclick=()=>$('public').close();
  async function loadPublic(){if(!locked)return;const data=await readJSON(await request());if(!locked)return;snapshot=data;render(data);$('private').hidden=false;}
  let editingProduct=null;
  function editEquipment(product) {
    editingProduct=product;
    for(const [field,key] of [['title','title'],['category','category'],['maker','manufacturer'],['model','model'],['notes','identification']])$('equipment-'+field).value=product[key]||'';
    window.ArkVehicleReferences?.edit(product);$('equipment-title').focus();$('equipment-form').scrollIntoView({block:'center',behavior:'smooth'});
  }
  const newId=prefix=>prefix+'-'+Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
  async function saveRecords(products,documents) {
    const config=await readJSON(await request('/configuration'));
    for(const [key,changes] of [['products',products],['documents',documents]]){const records=new Map(config[key].map(value=>[value.id,value]));for(const value of changes)records.set(value.id,value);config[key]=[...records.values()];}
    const preview=await json('/preview',config);
    return json('/approve',{token:preview.token});
  }
  $('equipment-form').onsubmit=async event=>{event.preventDefault();const button=event.submitter;button.disabled=true;try{
    const product={...(editingProduct||{}),id:editingProduct?.id||newId('equipment')};
    for(const [field,key] of [['title','title'],['category','category'],['maker','manufacturer'],['model','model'],['notes','identification']]){const value=$('equipment-'+field).value.trim();if(value)product[key]=value;else delete product[key];}
    window.ArkVehicleReferences?.contribute(product);await saveRecords([product],[]);editingProduct=product;
    try{await window.ArkVehicleReferences?.savePhoto(product);}catch(e){say('Equipment saved, but its photo was not saved. Retry Save equipment to save the photo. '+e.message);await refresh();return;}
    editingProduct=null;$('equipment-form').reset();window.ArkVehicleReferences?.clear();say('Equipment saved. Choose Add manual on its card.');await refresh();
  }catch(e){say(e.message);}finally{button.disabled=false;}};
  function manualMode(){const managed=$('manual-mode').value==='managed';$('manual-source').hidden=!managed;$('manual-upload').hidden=managed;for(const id of ['url','match','evidence','confirm'])$('manual-'+id).required=managed;$('manual-file').required=!managed;}
  function openManual(product,document=null){
    selectedProduct=product;selectedDocument=document;$('manual-form').reset();$('manual-heading').textContent=document?'Update manual':'Add manual';$('manual-equipment').textContent=product.title+' — '+[product.manufacturer,product.model].filter(Boolean).join(' ');
    $('manual-title').value=document?.title||'Owner manual';$('manual-mode').value=document?.mode||'manual';$('manual-mode').disabled=!!document;
    $('manual-url').value=document?.url||'';$('manual-match').value=document?.validation_text?.[0]||product.model||'';$('manual-evidence').value=document?.applicability||'';$('manual-page').value=document?.source_page||'';$('manual-candidates').replaceChildren();$('manual-discovery-message').textContent='';$('manual-message').textContent='';$('manual-inspection').hidden=true;if(!document)window.ArkVehicleReferences?.manual(product);manualMode();$('manual').showModal();
  }
  function openLabel(product){labelProduct=product;$('label-form').reset();$('label-equipment').textContent=product.title;$('label-message').textContent='';$('label-result').hidden=true;$('label-model').value=product.model||'';$('label').showModal();}
  $('label-cancel').onclick=()=>$('label').close();
  $('label-use').onclick=()=>{const product={...labelProduct};if($('label-model').value.trim())product.model=$('label-model').value.trim();$('label').close();editEquipment(product);say('Review the model and choose Save equipment.');};
  $('label-form').onsubmit=async event=>{event.preventDefault();const button=$('label-save');button.disabled=true;$('label-message').textContent='Saving the photo and reading its label…';try{
    const file=$('label-file').files[0];if(!file||!['image/jpeg','image/png'].includes(file.type)||file.size>12*1024**2)throw new Error('Choose a JPEG or PNG up to 12 MiB.');
    const result=await readJSON(await request('/equipment/'+encodeURIComponent(labelProduct.id)+'/label',{method:'POST',headers:{'Content-Type':file.type},body:file}));
    $('label-message').textContent=result.message+(result.ocr_available?'':' Automatic reading is not installed on this host. Enter the model from the photo.');$('label-text').value=result.text||'';$('label-model').value=result.suggested_model||labelProduct.model||'';$('label-result').hidden=false;$('label-file').value='';await refresh();
  }catch(e){$('label-message').textContent=e.message;}finally{button.disabled=false;}};
  $('manual-discover').onclick=async()=>{const button=$('manual-discover');button.disabled=true;$('manual-discovery-message').textContent='Reading the chosen manufacturer page…';$('manual-candidates').replaceChildren();try{
    const result=await json('/manual-candidates',{url:$('manual-page').value.trim()});$('manual-discovery-message').textContent=result.message;
    for(const candidate of result.candidates){const row=node('p');row.append(action(candidate.title,async()=>{$('manual-url').value=candidate.url;$('manual-inspection').hidden=true;$('manual-discovery-message').textContent='PDF selected. Check the model and review coverage before saving.';}));const link=node('a','Open PDF ↗');link.href=candidate.url;link.target='_blank';link.rel='noopener noreferrer';row.append(link);$('manual-candidates').append(row);}
  }catch(e){$('manual-discovery-message').textContent=e.message;}finally{button.disabled=false;}};
  $('manual-inspect').onclick=async()=>{const button=$('manual-inspect');button.disabled=true;$('manual-message').textContent='Downloading and reading the publisher PDF…';try{
    const result=await json('/inspect-manual',{product:selectedProduct.id,url:$('manual-url').value.trim(),match_text:$('manual-match').value.trim()});
    $('manual-inspection').hidden=false;$('manual-match-result').textContent=(result.matched?'The model/publication text was found. ':'That text was not found in the first 20 pages. ')+result.message;$('manual-excerpt').textContent=result.excerpt;$('manual-message').textContent='';
    if(result.matched&&!$('manual-evidence').value.trim())$('manual-evidence').value='Publisher PDF contains '+result.check_text+'; caretaker confirmed applicability.';
  }catch(e){$('manual-message').textContent=e.message;}finally{button.disabled=false;}};
  $('manual-mode').onchange=manualMode;
  $('manual-cancel').onclick=()=>$('manual').close();
  $('manual-form').onsubmit=async event=>{event.preventDefault();const button=$('manual-save');button.disabled=true;try{
    const d={...(selectedDocument||{}),id:selectedDocument?.id||newId('manual'),title:$('manual-title').value.trim(),products:selectedDocument?.products||[selectedProduct.id],mode:$('manual-mode').value};
    // Snapshot-only status and version fields are never configuration fields.
    for(const key of ['available','status','detail','last_checked','next_check','sha256','versions'])delete d[key];
    const file=$('manual-file').files[0];
    if(d.mode==='managed'){if($('manual-page').value.trim())d.source_page=$('manual-page').value.trim();d.url=$('manual-url').value.trim();d.validation_text=[$('manual-match').value.trim()];d.applicability=$('manual-evidence').value.trim();if(!$('manual-confirm').checked)throw new Error('Confirm the model match first.');}
    else if(!file||file.size>64*1024**2)throw new Error('Choose a PDF no larger than 64 MiB.');
    await saveRecords([selectedProduct],[d]);
    if(d.mode==='manual')await request('/documents/'+encodeURIComponent(d.id),{method:'POST',headers:{'Content-Type':'application/pdf'},body:file});
    $('manual').close();say(d.mode==='manual'?'Manual saved. Your supplied PDF will not be replaced automatically.':'Source saved. The Ark acquires and verifies the PDF automatically; earlier editions are retained.');await refresh();
  }catch(e){$('manual-message').textContent=e.message;}finally{button.disabled=false;}};
  $('unlock').onclick=async()=>{try{
    const authorization=await window.CaretakerAuth.authorization('Edit equipment references');
    const response=await request('',{headers:{Authorization:authorization}});snapshot=await readJSON(response);locked=false;$('private').hidden=false;$('editing').hidden=false;$('unlock').hidden=true;
    for(const id of ['check','backup','export-config'])$(id).hidden=false;$('lock').hidden=false;render(snapshot);say('Reference editing unlocked.');
    timer=setTimeout(refresh,60000);
  }catch(e){say(e.message);}};
  $('lock').onclick=()=>{window.CaretakerAuth.forget();clear();};
  window.addEventListener('caretaker-auth-changed',()=>{if(!window.CaretakerAuth.cachedAuthorization())clear();});
  $('config-file').onchange=async()=>{const f=$('config-file').files[0];if(!f)return;if(f.size>1024**2){say('Configuration exceeds 1 MiB.');return;}$('config').value=await f.text();token=null;};
  $('config').oninput=()=>{token=null;};
  $('preview-button').onclick=async()=>{try{const value=await json('/preview',JSON.parse($('config').value));token=value.token;$('preview-content').textContent=JSON.stringify(value.configuration,null,2);$('preview').showModal();}catch(e){say(e.message);}};
  $('approve').onclick=async()=>{try{if(!token)throw new Error('Preview the current configuration first.');const result=await json('/approve',{token});token=null;$('preview').close();say(result.message);await refresh();}catch(e){say(e.message);}};
  $('check').onclick=async()=>{try{const job=await json('/update',{});say(job.message);await refresh();}catch(e){say(e.message);}};
  $('export-config').onclick=async()=>{try{const response=await request('/configuration');const config=await readJSON(response);$('config').value=JSON.stringify(config,null,2);const url=URL.createObjectURL(new Blob([JSON.stringify(config,null,2)],{type:'application/json'}));const a=node('a');a.href=url;a.download='personal-reference-configuration.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);}catch(e){say(e.message);}};
  $('backup').onclick=async()=>{try{const response=await request('/backup',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'});const url=URL.createObjectURL(await response.blob());const a=node('a');a.href=url;a.download='dataark-personal-references.zip';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);}catch(e){say(e.message);}};
  $('restore').onclick=async()=>{try{const file=$('restore-file').files[0];if(!file || !$('restore-confirm').checked)throw new Error('Choose and confirm the reference backup first.');const response=await request('/restore',{method:'POST',headers:{'Content-Type':'application/zip','X-DataArk-Confirm':'RESTORE'},body:file});say((await readJSON(response)).message);$('restore-file').value='';$('restore-confirm').checked=false;await refresh();}catch(e){say(e.message);}};
  clear();
  window.ArkVehicleReferences?.init({request,readJSON,json,rerender:()=>{rendered='';if(snapshot)render(snapshot);}});
})();
