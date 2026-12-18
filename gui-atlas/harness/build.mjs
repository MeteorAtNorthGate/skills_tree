import {build} from 'vite';
import tailwind from '@tailwindcss/vite';
import fs from 'node:fs';
import {randomUUID} from 'node:crypto';
const outDir = 'dist';
fs.mkdirSync('preview',{recursive:true});
await build({configFile:false, plugins:[tailwind()], build:{outDir,emptyOutDir:true}, logLevel:'warn'});
if (!process.argv.includes('--only')) {
  const id = randomUUID();
  fs.writeFileSync('preview/web.request', id);
  let done=false;
  for(let n=0;n<90;n++) {
    await new Promise(resolve=>setTimeout(resolve,500));
    if(!fs.existsSync('preview/web.json'))continue;
    const report=JSON.parse(fs.readFileSync('preview/web.json','utf8'));
    if(report.id===id){ console.log(report); done=true; if(report.error)process.exitCode=1;break; }
  }
  if(!done)console.warn('Build succeeded, renderer not responding. Keep the compiled dist folder.');
}
