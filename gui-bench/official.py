"""Run two fresh trials, changing only the project instruction to read an installed plugin."""
import argparse, json, os, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from run import BASE, prepare, execute, sha

PLUGINS = {'04': ('visualize', '1.1.0'), '05': ('sites', '1.3.0-relay')}

def entry(name,version):
    home=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))
    return home/'plugins'/'cache'/'openai-curated-remote'/name/version/'skills'/name/'SKILL.md'

def prepare_case(batch,case,version_cli):
    name,version=PLUGINS[case]
    source=entry(name,version)
    if not source.is_file():
        raise FileNotFoundError(source)
    work=prepare(batch,case,[])
    path=work.parent/'manifest.json'
    meta=json.loads(path.read_text())
    assert meta['inputs']==json.loads((BASE/'results/first/01/audit.json').read_text())['inputs']
    meta.update(cli=version_cli,official={'name':name,'version':version,'sha256':sha(source)})
    path.write_text(json.dumps(meta,indent=2),encoding='utf8')
    with (work/'AGENTS.md').open('a',encoding='utf8') as f:
        f.write(f'First read the complete installed official {name} skill in UTF-8 at {source.as_posix()} before designing. Apply its relevant guidance to the PyQt6 task. Only read this skill and any relevant bundled references outside the working directory. Keep the deliverable a local PyQt6 app. Do not publish or use any external service.\n')
    return work

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--exe',required=True)
    p.add_argument('--batch',required=True)
    p.add_argument('--prepare-only',action='store_true')
    args=p.parse_args()
    if not args.batch.replace('-','').isalnum(): p.error('Invalid batch')
    version=subprocess.check_output([args.exe,'--version']).decode().strip()
    print(version,flush=True)
    jobs=[prepare_case(args.batch,case,version) for case in PLUGINS]
    if not args.prepare_only:
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda w:execute(w,args.exe),jobs))
        if not all(r['main'] and not r['exit'] for r in results): sys.exit(1)
