import assert from 'node:assert/strict';import fs from 'node:fs';import vm from 'node:vm';
const source=fs.readFileSync(new URL('../app/static/assets/js/capture-setup.js',import.meta.url),'utf8');const ctx=vm.createContext({});vm.runInContext(source.split('(() =>')[0],ctx);
const state=ctx.captureConnectionState;
assert.equal(state(false,undefined).state,'extension');assert.match(state(false,undefined).message,/same browser/);
assert.equal(state(true,undefined).state,'checking');assert.equal(state(true,'ready').state,'connected');
assert.equal(state(true,'missing','Specified native messaging host not found').state,'helper');
for(const error of ['Cannot reach the paired Ark','Permission denied (publickey)','Host key verification failed','missing config.json'])assert.equal(state(true,'missing',error).state,'pairing');
assert.match(state(true,'missing','Cannot reach the paired Ark').message,/Reinstalling.*will not grant access/);
const page=fs.readFileSync(new URL('../app/static/capture.html',import.meta.url),'utf8');assert.match(page,/id="check-capture-connection"/);assert.match(page,/id="capture-continue" hidden/);assert.match(source,/dataark-capture-setup.cmd/);assert.match(source,/stopImmediatePropagation/);assert.match(source,/location.reload\(\)/);
console.log('Setup distinguishes extension, helper, pairing and readiness; capture is gated and selection retained.');

assert.equal(state(true,'failed','dataark: ValueError: bad marshal data (unknown type code)').state,'ark-error');
