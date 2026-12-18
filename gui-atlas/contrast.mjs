// Conservative sample of visible web text over opaque solid backgrounds.
// Excludes SVG, media, effects, disabled controls and any unknown background.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {browser,openApp} from './render.mjs';
const base=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../.run-tmp/gui-atlas');
const [batch,...names]=process.argv.slice(2);
if(![batch,...names].every(x=>/^[a-z0-9-]+$/.test(x)))throw Error('invalid case');
const b=await browser();
try{
 for(const name of names){
  const lab=path.join(base,batch,name);
  if(fs.realpathSync(lab)!==lab)throw Error('unexpected path');
  let page;
  const result={};
  try{
    page=await openApp(b,path.join(lab,'app'),result);
    for(const [width,height] of [[1440,900],[1040,720]]){
      await page.setViewportSize({width,height});
      await page.waitForTimeout(380);
      const probe=fs.readFileSync(new URL('../skills/gui-design/scripts/scan-text.js',import.meta.url),'utf8');
      result[width]=await page.evaluate(probe);
    }
    console.log(name,...[1440,1040].map(w=>result[w].low.length+'/'+result[w].count),result[1440].low.map(r=>r.text+' '+r.ratio).slice(0,4).join(' '));
    const tmp=path.join(lab,'contrast.tmp');
    fs.writeFileSync(tmp,JSON.stringify(result,null,2),{flag:'wx'});
    fs.renameSync(tmp,path.join(lab,'contrast.json'));
  }finally{await page?.context().close()}
 }
}finally{await b.close()}
