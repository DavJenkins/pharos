/* VIN photos stay local; online identification requires a button press. */
(() => {
  'use strict';
  let api, finders=[], epoch=0, pending=false, photoURL=null;
  const $=id=>document.getElementById('reference-vehicle-'+id);
  const field=id=>document.getElementById('reference-equipment-'+id);
  const vehicle=p=>p.type==='vehicle' || (!p.type && (!!p.vin || p.category?.toLowerCase()==='vehicle'));
  function message(text){$('message').textContent=text;}
  function finder(make){return finders.find(f=>[f.make,...f.aliases].some(m=>m.toLowerCase()===make.trim().toLowerCase()));}
  function showFinder(make,target=$('finder')){
    target.replaceChildren();const f=finder(make);
    if(!f){target.textContent='No official finder is configured for this manufacturer. Add manual accepts a manufacturer page or your downloaded PDF.';return;}
    const link=document.createElement('a');link.href=f.url;link.target='_blank';link.rel='noopener noreferrer';link.textContent=f.make+' official manual finder \u2197';target.append(link);
    const note=document.createElement('p');note.textContent='Manufacturer selection page - not an exact manual match. '+f.instructions;target.append(note);
  }
  function typeChanged(fill=false){const active=$('type').value==='vehicle';$('fields').hidden=!active;if(fill && active && field('category').value==='Kitchen')field('category').value='Vehicle';}
  async function work(task){if(pending)return;pending=true;const current=epoch;const controls=['read','lookup','find'].map($);controls.forEach(b=>b.disabled=true);try{await task(current);}catch(e){if(current===epoch)message(e.message);}finally{if(current===epoch){pending=false;controls.forEach(b=>b.disabled=false);}}}
  function clear(){if(photoURL)URL.revokeObjectURL(photoURL);photoURL=null;$('preview').removeAttribute('src');$('preview').hidden=true;epoch++;pending=false;for(const id of ['read','lookup','find'])$(id).disabled=false;$('type').value='equipment';$('photo').value='';$('vin').value='';$('year').value='';$('text').textContent='';$('reading').hidden=true;$('candidates').replaceChildren();$('finder').replaceChildren();message('');typeChanged();}
  window.ArkVehicleReferences={
    init(context){api=context;$('type').onchange=()=>typeChanged(true);
      $('photo').onchange=()=>{if(photoURL)URL.revokeObjectURL(photoURL);const file=$('photo').files[0];photoURL=file?URL.createObjectURL(file):null;$('preview').hidden=!photoURL;if(photoURL)$('preview').src=photoURL;epoch++;pending=false;$('text').textContent='';$('reading').hidden=true;$('candidates').replaceChildren();for(const id of ['read','lookup','find'])$(id).disabled=false;message('Photo selected. Read it here or enter the VIN manually.');};
      $('read').onclick=()=>work(async current=>{const file=$('photo').files[0];if(!file)throw new Error('Choose a VIN plate or door-tag photo first.');message('Reading photo on the Data Ark...');const result=await api.readJSON(await api.request('/vehicle-photo',{method:'POST',headers:{'Content-Type':file.type},body:file}));if(current!==epoch)return;$('text').textContent=result.text;$('reading').hidden=false;$('reading').open=true;$('candidates').replaceChildren();for(const vin of result.candidates){const b=document.createElement('button');b.type='button';b.textContent='Review '+vin;b.onclick=()=>{$('vin').value=vin;message('Check every character against the photo, then choose Identify vehicle.');};$('candidates').append(b);}message(result.message+(result.candidates.length?' Select a candidate below.':' No complete VIN was recognized; enter it manually.'));});
      $('lookup').onclick=()=>work(async current=>{message('Identifying the confirmed VIN with NHTSA...');const result=await api.json('/vehicle-lookup',{vin:$('vin').value,year:$('year').value});if(current!==epoch)return;$('vin').value=result.vin;if(result.make)field('maker').value=result.make;if(result.model)field('model').value=result.model;if(result.year)$('year').value=result.year;if(!field('title').value)field('title').value=[result.year,result.make,result.model].filter(Boolean).join(' ');message(result.message);showFinder(result.make);});
      $('find').onclick=()=>{showFinder(field('maker').value);message('Check the model year, market and equipment in the manufacturer finder. Save equipment, then choose Add manual to keep a PDF on the Ark.');};
      fetch('/api/personal-reference/vehicle-finders',{cache:'no-store'}).then(r=>{if(!r.ok)throw new Error();return r.json();}).then(value=>{finders=value;api.rerender();}).catch(()=>message('Manual finder list is unavailable. You can still add a manufacturer page or PDF manually.'));
    }, clear,
    edit(product){clear();$('type').value=vehicle(product)?'vehicle':'equipment';$('vin').value=product.vin||'';$('year').value=product.year||'';typeChanged();},
    contribute(product){if(pending)throw new Error('Wait for vehicle identification to finish before saving.');product.type=$('type').value;if($('type').value!=='vehicle'){delete product.vin;return;}const vin=$('vin').value.trim().toUpperCase();if(vin&&!/^[A-HJ-NPR-Z0-9]{17}$/.test(vin))throw new Error('Check the complete 17-character VIN, or leave it blank for manual identification.');if(vin)product.vin=vin;else delete product.vin;const year=$('year').value.trim();if(year&&!/^\d{4}$/.test(year))throw new Error('Enter a four-digit model year.');if(year)product.year=year;else delete product.year;},
    async savePhoto(product){const file=$('type').value==='vehicle'&&$('photo').files[0];if(file)await api.request('/equipment/'+encodeURIComponent(product.id)+'/label',{method:'POST',headers:{'Content-Type':file.type,'X-DataArk-Label-Read':'skip'},body:file});},
    card(product,card){if(!vehicle(product))return false;card.append(Object.assign(document.createElement('p'),{textContent:[product.year,product.vin?'VIN '+product.vin:''].filter(Boolean).join(' \u00b7 ')}));const target=document.createElement('div');showFinder(product.manufacturer||'',target);card.append(target);return true;},
    manual(product){if(!vehicle(product))return;const f=finder(product.manufacturer||'');if(f)document.getElementById('reference-manual-page').value=f.url;document.getElementById('reference-manual-match').value=[product.year,product.model].filter(Boolean).join(' ').slice(0,120);}
  };
})();
