// Operate the compiled simulation in an isolated browser, only through visible controls.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {browser,openApp} from './render.mjs';
const base=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'../.run-tmp/gui-atlas');
const [batch,...names]=process.argv.slice(2);
if(![batch,...names].every(x=>/^[a-z0-9-]+$/.test(x)))throw Error('invalid case');
const b=await browser();
try{for(const name of names){
  const lab=path.join(base,batch,name);
  if(fs.realpathSync(lab)!==lab)throw Error('unexpected lab');
  const out={steps:[],checks:[]};
  let page;
  try {
    page=await openApp(b,path.join(lab,'app'),out);
    page.setDefaultTimeout(2200);
    page.on('dialog',async d=>{out.dialog=d.message();await (out.cancel?d.dismiss():d.accept())});
    await page.waitForTimeout(450);
    const controls=page.locator('button:visible,[role="button"]:visible,[role="tab"]:visible,[role="radio"]:visible,[role="option"]:visible,[role="row"][tabindex]:visible,label:visible');
    async function find(re,last=false){
      const candidates=await controls.evaluateAll(all=>all.map(el=>(el.innerText||el.getAttribute('aria-label')||el.title||'').replace(/\s/g,'')));
      const matches=candidates.map((t,i)=>[i,t]).filter(([i,t])=>re.test(t));
      const pick=last?matches.at(-1):matches[0];
      return pick?controls.nth(pick[0]):null;
    }
    const visible=async()=>page.locator('body').innerText();
    async function click(re,last=false) {
      let el=await find(re,last);
      if(!el){
        for(const selector of await page.locator('select:visible').all()){
          const options=await selector.locator('option').allTextContents();
          const index=options.findIndex(label=>re.test(label.replace(/\s/g,'')));
          if(index>=0){
            await selector.selectOption({index});
            out.steps.push(options[index]);
            await page.waitForTimeout(150);
            return;
          }
        }
      }
      if(!el)throw Error('Cannot locate '+re);
      out.steps.push((await el.innerText()).replace(/\s+/g,' ').slice(0,80));
      await el.click();
      await page.waitForTimeout(150);
    }
    const check=(key,test)=>{
      if(!test)throw Error('Check failed: '+key);
      out.checks.push(key);
    };
    const initial=await visible();
    check('six devices',[/937B/i,/200/,/SPCe/i,/C1/i,/MPCq/i,/6487/].every(re=>re.test(initial)));
    const stop=/^(?:.*泵)?(?:停止|停机|停泵|关闭|停运|停用|关停)/;
    const start=/^(?:.*泵)?(?:启动|开启|开机|启泵|启用|开泵|重新启动)/;
    const cancel=/取消|返回|放弃/;
    const confirm=/确认|确定|执行|继续|^是$/;
    async function action(re,abort=false){
      out.cancel=abort;
      out.dialog='';
      await click(re);
      const prompt=await visible();
      check('confirm target',!!out.dialog ? /spce|离子泵/i.test(out.dialog) : /spce|离子泵/i.test(prompt) && !!await find(cancel));
      if(!out.dialog)await click(abort?cancel:confirm,true);
      await page.waitForTimeout(420);
    }
    if(!await find(stop))await click(/spce/i);
    await action(stop,true);
    check('cancel',await find(stop));
    await action(stop);
    await page.waitForTimeout(850);
    check('stopped',await find(start));
    await action(start);
    await page.waitForTimeout(600);
    check('restarted',await find(stop));
    if(!await find(/^重连$|^重新连接$/))await click(/6487/i);
    await click(/重连|重新连接|尝试连接|恢复连接|重新接入|重试/,true);
    if(await find(cancel)&&await find(confirm))await click(confirm,true);
    await page.waitForTimeout(2400);
    out.recovery=(await visible()).split('\n').filter(l=>/6487|nA|pA|重连|恢复|连接成功/i.test(l)).slice(-15);
    check('reconnected',!await find(/^(重新连接|重连|尝试重连|恢复连接)$/)&&/恢复|重连成功|连接成功|6\s*\/\s*6|全部在线|已重连|通讯正常|通信正常/.test(await visible()));
    if(await page.locator('dialog:visible,[role="dialog"]:visible').count())await page.keyboard.press('Escape');
    await click(/^(?:近|最近|过去)?1(?:分钟|min|m|分)$/i);
    await click(/^(?:离子泵|泵|SPCe)?电压(?:[（(].*)?$/i);
    await click(/^(?:近|最近|过去)?5(?:分钟|min|m|分)$/i);
    await click(/^(?:告警|报警)(?:[（(]?\d+[）)]?)?$/);
    await click(/^操作(?:[（(]?\d+[）)]?)?$/);
    await click(/^全部(?:[（(]?\d+[）)]?)?$/);
    out.checks.push('range, series, filters clicked');
  }catch(e){
    out.issue=String(e).slice(0,350);
    if(page)out.visible=(await page.locator('body').innerText().catch(()=>'' )).slice(0,1800);
  }finally{if(page)await page.context().close()}
  console.log(name,out.checks.join(', '),out.issue||'OK',out.errors);
  const tmp=path.join(lab,'web-check.tmp');
  fs.writeFileSync(tmp,JSON.stringify(out,null,2),{flag:'wx'});
  fs.renameSync(tmp,path.join(lab,'web-check.json'));
}}finally{await b.close()}
