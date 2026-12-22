const fs=require('fs'),path=require('path'),assert=require('assert/strict');
const {chromium}=require(process.env.ARK_PLAYWRIGHT||'playwright');
const root=path.resolve(__dirname,'..'),VIN='1HGCM82633A004352';
(async()=>{const browser=await chromium.launch({channel:'chrome',headless:true});try{
 for(const width of [390,1280]){
  const p=await browser.newPage({viewport:{width,height:950}}),errors=[];
  let config={schema:1,products:[],documents:[]},plan,lookups=0,photos=0,savedPhotos=0,held=null,hold=false,offline=false;
  p.on('pageerror',e=>errors.push(e.message));
  await p.route('**/*',async r=>{
   const u=new URL(r.request().url());if(u.hostname!=='ark.test')throw new Error('Unexpected external request: '+u.hostname);
   if(u.pathname==='/personal-reference.html')return r.fulfill({path:path.join(root,'app/static/personal-reference.html'),contentType:'text/html; charset=utf-8'});
   if(u.pathname==='/assets/js/caretaker-auth.js')return r.fulfill({contentType:'text/javascript',body:"window.CaretakerAuth={cachedAuthorization:()=> 'test',authorization:async()=> 'test',rejected:()=>{},isRemembered:()=>true,forget:()=>{}}"});
   if(u.pathname.startsWith('/assets/')){const file=path.join(root,'app/static',u.pathname);return fs.existsSync(file)?r.fulfill({path:file,contentType:file.endsWith('.js')?'text/javascript':undefined}):r.fulfill({status:404});}
   const route=u.pathname.replace('/api/personal-reference','');let value;
   if(route==='/vehicle-finders')value=JSON.parse(fs.readFileSync(path.join(root,'deploy/reference/vehicle-manual-finders.json'))).makers;
   else if(route==='/configuration')value=config;
   else if(route==='/preview'){plan=r.request().postDataJSON();value={token:'preview'};}
   else if(route==='/approve'){config=plan;value={message:'Saved'};}
   else if(route==='/vehicle-photo'){photos++;value={ocr_available:true,text:'VIN: '+VIN,candidates:[VIN],message:'Check every character.'};}
   else if(route==='/vehicle-lookup'){if(offline)return r.fulfill({status:400,json:{detail:'NHTSA identification is unavailable. Enter year, make and model manually.'}});lookups++;assert.equal(r.request().postDataJSON().vin,VIN);value={vin:VIN,make:'HONDA',model:'Accord',year:'2003',complete:true,message:'Confirm these details.'};if(hold){held=()=>r.fulfill({json:value});return;}}
   else if(route.endsWith('/label')){savedPhotos++;assert.equal(r.request().headers()['x-dataark-label-read'],'skip');value={message:'Saved'};}
   else if(route==='')value={...config,documents:[]};else throw new Error('Unexpected route '+route);
   await r.fulfill({json:value});
  });
  await p.goto('http://ark.test/personal-reference.html');await p.getByRole('button',{name:'Unlock',exact:true}).click();
  await p.locator('#reference-vehicle-type').selectOption('vehicle');
  const image=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jBp0AAAAASUVORK5CYII=','base64');
  await p.locator('#reference-vehicle-photo').setInputFiles({name:'vin.png',mimeType:'image/png',buffer:image});
  await p.getByRole('button',{name:'Read VIN photo',exact:true}).click();await p.getByRole('button',{name:'Review '+VIN}).click();assert.equal(photos,1);assert.equal(lookups,0);assert.equal(config.products.length,0);
  await p.getByRole('button',{name:'Identify vehicle with NHTSA'}).click();await p.locator('#reference-equipment-model').filter({visible:true});await p.waitForFunction(()=>document.getElementById('reference-equipment-model').value==='Accord');
  assert.equal(lookups,1);assert.equal(await p.locator('#reference-vehicle-year').inputValue(),'2003');await p.locator('#reference-vehicle-fields').screenshot({path:path.join(root,'output','vehicle-form-'+width+'.png')});
  await p.getByRole('button',{name:'Save equipment',exact:true}).click();await p.getByRole('heading',{name:'2003 HONDA Accord',exact:true}).waitFor();assert.equal(savedPhotos,1);assert.equal(config.products[0].vin,VIN);assert.equal(config.products[0].type,'vehicle');
  const card=p.locator('#reference-products article').first();assert(await card.getByRole('link',{name:'Honda official manual finder'}).count());
  await card.getByRole('button',{name:'Add manual',exact:true}).click();assert.equal(await p.locator('#reference-manual-page').inputValue(),'https://mygarage.honda.com/s/manuals-search?brand=honda');assert.equal(await p.locator('#reference-manual-match').inputValue(),'2003 Accord');assert.equal(await p.locator('#reference-manual-confirm').isChecked(),false);await p.getByRole('button',{name:'Cancel',exact:true}).click();
  // Manual year/make/model works without transmitting a VIN.
  await p.locator('#reference-vehicle-type').selectOption('vehicle');await p.locator('#reference-equipment-title').fill('Manual vehicle');await p.locator('#reference-equipment-maker').fill('Toyota');await p.locator('#reference-equipment-model').fill('Camry');await p.locator('#reference-vehicle-year').fill('2018');await p.getByRole('button',{name:'Find official owner'}).click();assert.equal(lookups,1);await p.getByRole('button',{name:'Save equipment',exact:true}).click();await p.getByRole('heading',{name:'Manual vehicle',exact:true}).waitFor();assert.equal(config.products[1].year,'2018');assert(!config.products[1].vin);
  // Failed online lookup preserves manual details and permits manual completion.
  await card.getByRole('button',{name:'Edit equipment',exact:true}).click();offline=true;await p.getByRole('button',{name:'Identify vehicle with NHTSA'}).click();await p.getByText('NHTSA identification is unavailable. Enter year, make and model manually.',{exact:true}).waitFor();assert.equal(await p.locator('#reference-equipment-model').inputValue(),'Accord');offline=false;
  // A late result must not restore cleared data after Lock now.
  await card.getByRole('button',{name:'Edit equipment',exact:true}).click();hold=true;await p.getByRole('button',{name:'Identify vehicle with NHTSA'}).click();await p.waitForTimeout(100);assert(held);await p.getByRole('button',{name:'Lock now',exact:true}).click();await held();await p.waitForTimeout(100);assert.equal(await p.locator('#reference-vehicle-vin').inputValue(),'');assert.equal(await p.locator('#reference-vehicle-text').textContent(),'');
  assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.deepEqual(errors,[]);await p.screenshot({path:path.join(root,'output','vehicle-reference-'+width+'.png'),fullPage:true});await p.close();
  console.log('PASS vehicle photo review, explicit VIN lookup, manual entry, saved photo, official finder, manual prefill, lock race and layout at '+width);
 }
}finally{await browser.close();}})().catch(e=>{console.error(e);process.exit(1);});
