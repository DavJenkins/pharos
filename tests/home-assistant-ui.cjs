const fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
let playwright;try{playwright=require('playwright')}catch{playwright=require(process.env.PLAYWRIGHT_MODULE||'C:/Users/Dave/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright')}
const root=path.resolve(__dirname,'..');
(async()=>{const browser=await playwright.chromium.launch({channel:'chrome',headless:true});try{for(const width of [390,1280]){
 const page=await browser.newPage({viewport:{width,height:820}});let writes=[],tests=0,reads=0,errors=[];
 page.on('pageerror',e=>errors.push(e.message));
 await page.route('https://ha-settings.test/**',async route=>{
  const url=new URL(route.request().url());
  if(url.pathname.startsWith('/api/')){assert.equal(route.request().headers().authorization,'Basic mock');if(route.request().method()==='POST'){
   if(url.pathname.endsWith('/test')){tests++;return route.fulfill({json:{ok:false,message:'Could not confirm the connection. Check the saved address, token, and network.'}})}
   const payload=route.request().postDataJSON();writes.push(payload);return route.fulfill({json:{enabled:payload.enabled,url:payload.url,token_configured:true,inbound_configured:true}});
  }reads++;return route.fulfill({json:{enabled:true,url:'http://homeassistant.local:8123',token_configured:true,inbound_configured:true}})}
  if(url.pathname==='/')return route.fulfill({body:'<!doctype html><body></body>',contentType:'text/html'});
  const file=path.join(root,'app/static',url.pathname);return fs.existsSync(file)?route.fulfill({path:file}):route.abort();
 });
 await page.goto('https://ha-settings.test/');await page.setContent('<link rel="stylesheet" href="/assets/css/ark-dialogs.css"><div id="actions"></div><script>window.CaretakerAuth={authorization:async()=>"Basic mock",cachedAuthorization:()=>"Basic mock",rejected:()=>{}};</script><script src="/assets/js/home-assistant.js"></script>');
 await page.waitForFunction(()=>!!window.ArkHomeAssistant);await page.evaluate(()=>ArkHomeAssistant.addControls(document.querySelector('#actions')));
 assert.equal(reads,0);assert.equal(writes.length,0);await page.locator('#actions button').click();await page.locator('form').waitFor();assert.equal(reads,1);
 assert.equal(await page.locator('[data-token]').inputValue(),'');assert(await page.locator('[data-create]').isHidden());
 assert(await page.locator('dialog').evaluate(e=>e.scrollWidth<=e.clientWidth));assert(await page.locator('.ark-dialog-body').evaluate(e=>e.scrollWidth<=e.clientWidth));
 await page.locator('[data-enabled]').uncheck();assert.equal(writes.length,0);await page.getByRole('button',{name:'Save',exact:true}).click();await page.getByText('Settings saved. Delivery and Home Assistant token commands are disabled. Queued reports and credentials are retained.').waitFor();
 assert.deepEqual(writes,[{enabled:false,url:'http://homeassistant.local:8123',token:''}]);
 await page.getByRole('button',{name:'Test saved connection'}).click();await page.getByText('Could not confirm the connection. Check the saved address, token, and network.').waitFor();assert.equal(tests,1);
 await page.locator('[data-token]').fill('unsaved-secret');await page.screenshot({path:path.join(root,'../output/ha-settings-'+width+'.png')});
 await page.evaluate(()=>{CaretakerAuth.cachedAuthorization=()=>null;window.dispatchEvent(new Event('caretaker-auth-changed'))});assert(await page.locator('form').isHidden());assert.equal(await page.locator('[data-token]').inputValue(),'');
 await page.getByRole('button',{name:'Close',exact:true}).click();assert.equal(errors.length,0,errors.join('\n'));await page.close();console.log('PASS HA settings: explicit save/test, credential preservation, lock cleanup, layout '+width);
 }}finally{await browser.close()}})().catch(error=>{console.error(error);process.exit(1)});
