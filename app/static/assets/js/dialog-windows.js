"use strict";
(() => {
 const margin=8;
 const sizes=new ResizeObserver(entries=>{for(const {target:dialog} of entries){if(dialog.open&&dialog.style.left){const r=dialog.getBoundingClientRect();position(dialog,r.left,r.top);}}});
 function position(dialog,left,top){
  const r=dialog.getBoundingClientRect();
  dialog.style.left=Math.max(margin,Math.min(left,innerWidth-r.width-margin))+'px';
  dialog.style.top=Math.max(margin,Math.min(top,innerHeight-r.height-margin))+'px';
  dialog.style.right='auto';dialog.style.bottom='auto';dialog.style.margin='0';
 }
 function enhance(dialog){
  if(dialog.dataset.windowControls)return;
  const heading=dialog.querySelector('.ark-dialog-header,h2');if(!heading)return;
  dialog.dataset.windowControls='true';dialog.classList.add('ark-window');heading.classList.add('ark-window-handle');
  sizes.observe(dialog);heading.tabIndex=0;heading.title='Drag to move. Use arrow keys when focused to move this window.';
  heading.addEventListener('keydown',event=>{if(event.target!==heading)return;const delta={ArrowLeft:[-16,0],ArrowRight:[16,0],ArrowUp:[0,-16],ArrowDown:[0,16]}[event.key];if(!delta)return;event.preventDefault();const r=dialog.getBoundingClientRect();position(dialog,r.left+delta[0],r.top+delta[1]);});
  heading.addEventListener('pointerdown',event=>{
   if(event.button!==0||event.target.closest('button,a,input,select,textarea'))return;
   const r=dialog.getBoundingClientRect(),x=event.clientX,y=event.clientY;heading.setPointerCapture(event.pointerId);event.preventDefault();
   const move=e=>position(dialog,r.left+e.clientX-x,r.top+e.clientY-y);
   const stop=()=>{heading.removeEventListener('pointermove',move);heading.removeEventListener('pointerup',stop);heading.removeEventListener('pointercancel',stop);};
   heading.addEventListener('pointermove',move);heading.addEventListener('pointerup',stop);heading.addEventListener('pointercancel',stop);
  });
 }
 const scan=()=>document.querySelectorAll('dialog[open]').forEach(enhance);
 new MutationObserver(scan).observe(document.documentElement,{subtree:true,childList:true,attributes:true,attributeFilter:['open']});scan();
 addEventListener('resize',()=>document.querySelectorAll('dialog[open].ark-window').forEach(dialog=>{if(dialog.style.left){const r=dialog.getBoundingClientRect();position(dialog,r.left,r.top);}}));
})();
