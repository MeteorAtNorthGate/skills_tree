// Serve only a single build in memory. No listening port, network or user profile.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {chromium} from 'playwright-core';
const here=path.dirname(fileURLToPath(import.meta.url));
const labs=path.resolve(here,'../.run-tmp/gui-atlas');
const kinds={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2','.json':'application/json'};
const origin='http://atlas.invalid';
const delay=ms=>new Promise(r=>setTimeout(r,ms));
function local(dir,file){
  const target=path.resolve(dir,file);
  if(!target.startsWith(dir+path.sep)||fs.realpathSync(target)!==target||fs.statSync(target).size>10000000)throw Error('Invalid path');
  return fs.readFileSync(target);
}
export async function browser(){
  return chromium.launch({channel:'chrome',headless:true,chromiumSandbox:true});
}
export async function openApp(b,app,report={}){
  const ctx=await b.newContext({viewport:{width:1440,height:900},locale:'zh-CN',serviceWorkers:'block',acceptDownloads:false,offline:true});
  try{
    const dir=path.join(app,'dist');
    await ctx.route('**/*',async route=>{
      const url=new URL(route.request().url());
      if(url.origin!==origin)return route.abort();
      const file=url.pathname==='/'?'index.html':url.pathname.slice(1);
      const contentType=kinds[path.extname(file)];
      if(!contentType)return route.abort();
      try{
        const body=local(dir,file);
        await route.fulfill({body,contentType,headers:{'Content-Security-Policy':"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; connect-src 'none'; frame-src 'none'; object-src 'none'; base-uri 'none'"}})
      }catch{await route.abort()}
    });
    const page=await ctx.newPage();
    report.errors=[];
    page.on('pageerror',e=>report.errors.push(e.message.slice(0,200)));
    page.setDefaultTimeout(6000);
    await page.goto(origin);
    await page.evaluate(()=>document.fonts.ready);
    return page;
  }catch(e){await ctx.close();throw e}
}
async function snap(b,app,id){
  const out=path.join(app,'preview');
  const report={id};
  let page;
  try{
    page=await openApp(b,app,report);
    for(const [label,width,height] of [['web',1440,900],['web-small',1040,720]]){
      await page.setViewportSize({width,height});
      await page.waitForTimeout(750);
      report[label]=await page.evaluate(()=>({
        size:[innerWidth,innerHeight],scroll:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],
        text:document.body.innerText.length,
        check_text:[...document.querySelectorAll('body *')].filter(e=>e.childElementCount===0&&e.clientWidth>0&&e.scrollWidth>e.clientWidth+2&&e.textContent.trim()).map(e=>e.textContent.slice(0,40)).slice(0,20)
      }));
      const png=await page.screenshot({animations:'disabled'});
      write(out,label+'.png',png);
    }
  }catch(e){report.error=String(e).slice(0,400)}
  finally{await page?.context().close()}
  write(out,'web.json',JSON.stringify(report,null,2));
  console.log(path.basename(path.dirname(app)),report.error||report.web);
}
function write(dir,name,data){
  if(fs.realpathSync(dir)!==dir)throw Error('Unexpected destination');
  const temp=path.join(dir,'.'+name+'.tmp');
  fs.writeFileSync(temp,data,{flag:'wx'});
  fs.renameSync(temp,path.join(dir,name));
}
async function serve(batch){
  if(!/^[a-zA-Z0-9-]+$/.test(batch))throw Error('Invalid batch');
  const base=path.join(labs,batch);
  const b=await browser();
  try{
    const seen=new Set();
    console.log('Chrome',b.version(),batch);
    while(!fs.existsSync(path.join(base,'stop'))){
      for(const slug of fs.readdirSync(base).filter(x=>/^[a-z0-9-]+$/.test(x))){
        const app=path.join(base,slug,'app');
        let id;
        try{id=local(app,'preview/web.request').toString()}catch{continue}
        if(!/^[a-f0-9-]{36}$/.test(id)||seen.has(id))continue;
        await snap(b,app,id);
        seen.add(id);
      }
      await delay(350);
    }
  }finally{await b.close()}
}
if(path.resolve(process.argv[1])===fileURLToPath(import.meta.url))await serve(process.argv[2]);
