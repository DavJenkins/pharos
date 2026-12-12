"use strict";
// Keep the selected reference in the fragment so existing capture extensions also connect.
function captureSelectedAsset(href){const url=new URL(href);return url.searchParams.get('asset')||new URLSearchParams(url.hash.slice(1)).get('asset');}
function captureNormalizedAddress(href){
 const url=new URL(href);if(url.pathname!=='/capture.html'||!url.search)return null;
 const fragment=new URLSearchParams(url.hash.slice(1)),asset=captureSelectedAsset(href);
 const next=new URLSearchParams();if(asset)next.set('asset',asset);
 if(url.hash==='#capture-setup'||fragment.get('setup')==='1')next.set('setup','1');
 return url.origin+url.pathname+(next.size?'#'+next.toString():'');
}
window.ArkCaptureAddress={selected:captureSelectedAsset,normalize:captureNormalizedAddress};
const captureCanonical=captureNormalizedAddress(location.href);
if(captureCanonical)location.replace(captureCanonical);
else if(new URLSearchParams(location.hash.slice(1)).get('setup')==='1')document.addEventListener('DOMContentLoaded',()=>document.getElementById('capture-setup')?.scrollIntoView({block:'start'}),{once:true});
