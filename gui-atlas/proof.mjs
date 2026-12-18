// Validate the local gallery in a fresh browser profile and export its print & contact views.
import assert from 'node:assert/strict';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import fs from 'node:fs';
import {browser} from './render.mjs';
const here=path.dirname(fileURLToPath(import.meta.url));
const b=await browser();
const errors=[];
try{
  const context=await b.newContext({viewport:{width:1600,height:1000},locale:'zh-CN',offline:true,serviceWorkers:'block'});
  await context.route(/^https?:/,r=>r.abort());
  const p=await context.newPage();
  p.setDefaultTimeout(6000);
  p.on('pageerror',e=>errors.push(e.message));
  const load=async()=>{
    await p.goto(pathToFileURL(path.join(here,'report.html')).href);
    await p.evaluate(async()=>{await document.fonts.ready});
  };
  async function images(){
    await p.evaluate(async()=>{
      const imgs=[...document.querySelectorAll('main img')];
      for(const img of imgs)img.loading='eager';
      await Promise.all(imgs.map(img=>img.decode()));
      if(imgs.some(img=>img.naturalWidth!==+img.getAttribute('width')||img.naturalHeight!==+img.getAttribute('height')))throw Error('wrong image size');
    });
  }
  await load();
  const count=await p.locator('article').count();
  const full=process.argv.includes('--export');
  assert(count>=2);
  if(full)assert.equal(count,20);
  const styles=await p.locator('article a[href^="../skills/style-"]').evaluateAll(links=>links.map(link=>link.href));
  assert.equal(new Set(styles).size,count);
  for(const link of styles)assert(fs.statSync(fileURLToPath(link)).isFile());
  await images();
  await p.selectOption('#filter','tuned');
  const tunedCount=await p.locator('article').count();
  assert(tunedCount>0);
  await images();
  await p.locator('article .swap').first().click();
  assert(!(await p.locator('.shot img').first().getAttribute('src')).includes('tuned-'));
  await images();
  await p.locator('article .swap').first().click();
  assert((await p.locator('.shot img').first().getAttribute('src')).includes('tuned-'));
  await p.selectOption('#filter','all');
  await p.locator('summary').first().click();
  assert.equal(await p.locator('.map').first().locator('span').count(),25);
  await p.locator('summary').first().click();
  await p.locator('#size button').last().click();
  await images();
  await p.locator('.shot').first().click();
  assert.equal(await p.locator('#viewer img').count(),1);
  await p.keyboard.press('ArrowDown');
  assert.match(await p.locator('#viewer img').getAttribute('src'),/desktop-small.png/);
  await p.keyboard.press('ArrowRight');
  await p.locator('#zoom').click();
  assert(await p.locator('#stage.raw').isVisible());
  await p.locator('#resize').click();
  await p.keyboard.press('Escape');
  await p.locator('#blind').click();
  assert.equal(await p.locator('.reading').count(),0);
  await p.locator('#blind').click();
  for(let i=0;i<2;i++)await p.locator('article input').nth(i).check();
  await p.locator('#compare').click();
  assert.equal(await p.locator('#stage img').count(),2);
  await p.locator('#platform').click();
  await p.locator('#close').click();
  await p.locator('.mark').first().click();
  await p.locator('.write').first().click();
  await p.locator('textarea').first().fill('审核');
  await p.selectOption('#filter','marked');
  assert.equal(await p.locator('article').count(),1);
  const download=p.waitForEvent('download');
  await p.locator('#export').click();
  const result=JSON.parse(fs.readFileSync(await (await download).path(),'utf8'));
  assert.equal(result[0].意见,'审核');
  assert.equal(result[0].技能,path.basename(path.dirname(fileURLToPath(styles[0]))));
  await p.reload();
  assert.equal(await p.locator('.marked').count(),1);
  await p.evaluate(()=>localStorage.removeItem('gui-atlas-feedback-v1'));
  await load();
  for(const width of [375,1040,1440]){
    await p.setViewportSize({width,height:900});
    assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth),width);
  }
  await images();
  if(full){
    await p.evaluate(()=>{
      for(const article of document.querySelectorAll('article')){
        const pair=article.querySelector('.pair');
        const small=pair.cloneNode(true);
        small.classList.add('compact-proof');
        for(const img of small.querySelectorAll('img')){
          img.src=img.src.replace(/\.png$/,'-small.png');
          img.width=1040;
          img.height=720;
        }
        for(const size of small.querySelectorAll('figcaption span'))size.textContent='1040 × 720';
        pair.after(small);
      }
    });
    await images();
    await p.addStyleTag({content:`
      @media screen{.compact-proof{display:none}}
      @media print{
        @page{size:A3 landscape;margin:8mm}
        article{padding:0}
        .pair{max-width:1290px;margin:8px auto 0;gap:20px}
        .row,.reading,footer{max-width:1290px;margin:auto}
        .reading{font-size:15px;gap:20px;margin:10px auto;line-height:1.45}
        footer{display:block!important;font-size:14px}
        footer .row{display:none}
        figcaption{line-height:18px;margin-bottom:3px}
      }
    `});
    await p.emulateMedia({media:'print'});
    await p.pdf({path:path.join(here,'review.pdf'),preferCSSPageSize:true,printBackground:true});
    await p.emulateMedia({media:'screen'});
    await p.evaluate(()=>document.getElementById('meta').textContent='Cathode Hub × SLbench　/　20 套风格　/　40 张大窗口截图　/　1440 × 900');
    await p.setViewportSize({width:1840,height:1100});
    await p.addStyleTag({content:`
      .controls,nav,.info,.bottom,.pick,footer,.reading,textarea,.colors{display:none!important}
      .wrapper{width:96%}article{padding:14px 0 18px} .pair{margin-top:4px}
      .mast{padding:18px 0}h1{font-size:34px}h2{font-size:22px}
    `});
    await p.screenshot({path:path.join(here,'overview.png'),fullPage:true});
  }
  assert.deepEqual(errors,[]);
  console.log('Verified',count,'styles, both sizes and platforms, comparison, notes, export and viewport widths.');
}finally{await b.close()}
