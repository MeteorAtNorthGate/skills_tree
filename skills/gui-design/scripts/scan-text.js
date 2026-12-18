// Evaluate this expression within the page. Read-only. Inspect overlaps and layered backgrounds manually.
(() => {
  const rgb=s=>s?.match(/^rgb\((\d+), (\d+), (\d+)\)$/)?.slice(1).map(Number);
  const lum=rgb=>rgb.map(v=>v/255).map(v=>v<=.04045?v/12.92:((v+.055)/1.055)**2.4).reduce((v,c,i)=>v+c*[.2126,.7152,.0722][i],0);
  const hex=rgb=>'#'+rgb.map(v=>v.toString(16).padStart(2,'0')).join('');
  const samples=[];
  const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  nodes:while(walker.nextNode()){
    const node=walker.currentNode;
    const parent=node.parentElement;
    if(!node.nodeValue.trim()||!(parent instanceof HTMLElement)||parent.closest('svg,canvas,script,style,[disabled],[aria-disabled=true]'))continue;
    const range=document.createRange();
    range.selectNodeContents(node);
    const rect=range.getBoundingClientRect();
    if(rect.width<2||rect.height<2||rect.left<0||rect.right>innerWidth||rect.top<0||rect.bottom>innerHeight)continue;
    const style=getComputedStyle(parent);
    if(style.visibility!=='visible'||style.textShadow!=='none'||style.webkitTextFillColor!==style.color)continue;
    const fg=rgb(style.color);
    if(!fg)continue;
    let bg;
    for(let el=parent;el;el=el.parentElement){
      const s=getComputedStyle(el);
      if(s.opacity!=='1'||s.mixBlendMode!=='normal'||s.filter!=='none')continue nodes;
      if(!bg){
        if(s.backgroundImage!=='none'||s.backdropFilter!=='none')continue nodes;
        if(s.backgroundColor!=='rgba(0, 0, 0, 0)'){
          bg=rgb(s.backgroundColor);
          if(!bg)continue nodes;
        }
      }
    }
    if(!bg)continue;
    const size=parseFloat(style.fontSize);
    const min=size>=24||(size>=18.67&&+style.fontWeight>=700)?3:4.5;
    const [lo,hi]=[lum(fg),lum(bg)].sort((a,b)=>a-b);
    const ratio=(hi+.05)/(lo+.05);
    samples.push({text:node.nodeValue.trim().slice(0,32),fg:hex(fg),bg:hex(bg),ratio:+ratio.toFixed(3),min,size,rect:[rect.x,rect.y,rect.width,rect.height].map(Math.round),fail:ratio<min});
  }
  return {count:samples.length,low:samples.filter(s=>s.fail),min:Math.min(...samples.map(s=>s.ratio))};
})();
