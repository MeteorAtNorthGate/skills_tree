"""Run three fresh Codex CLI sessions with separate SkillTree installations."""
import argparse, concurrent.futures, hashlib, json, os, shutil, subprocess, sys, time
from pathlib import Path
BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
sys.path.insert(0,str(ROOT))
from skilltree.library import Layout, index_skill
from skilltree.deploy import plan_deploy
from skilltree.storage import copy_to_workspace, snapshot, digest, validate
from datetime import datetime

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
GROUPS = {'01':[], '02':['gui-first-pass'], '03':['gui-first-pass','gui-sakura-glass']}
def prepare(batch, case, names):
    lab = ROOT/'.run-tmp'/'gui-bench'/batch/case
    work = lab/'app'
    work.mkdir(parents=True, exist_ok=False)
    layout=Layout(lab/'source',work/'.agents',lab/'user')
    record={'case':case,'skills':{},'inputs':{}}
    for name in names:
        path = ROOT/'skills'/name
        source = snapshot(path,clean=True)
        validate(source,name)
        clone = copy_to_workspace(layout,index_skill(path,'local'))
        deploy = plan_deploy(layout,index_skill(clone,'local'))
        assert not deploy.config_changed and deploy.destination == work/'.agents'/'skills'/name
        deploy.apply()
        assert snapshot(deploy.destination)==source
        record['skills'][name] = digest(source)
    for name in ['brief.txt','capture.py','fixture.py']:
        shutil.copyfile(BASE/name,work/name)
        record['inputs'][name]=sha(work/name)
    policy = 'Read brief.txt and fixture.py in UTF-8. Work only here. Do not inspect parent directories, other workspaces, session logs or external projects. Do not use the network or install anything. Do not change the input or renderer. You may run capture.py and inspect its results. Do not delegate further when you are the implementer.\n'
    for name in names:
        policy+=f"Before designing, read and apply .agents/skills/{name}/SKILL.md in UTF-8.\n"
    (work/'AGENTS.md').write_text(policy,encoding='utf-8')
    (lab/'manifest.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    return work

def execute(work,exe):
    lab=work.parent
    prompt = """For this single task, start exactly one fresh subagent with no inherited history (fork_turns=none if supported). Use default model and reasoning. Give it only this request verbatim: 'Please implement the user request in brief.txt in this working directory. Follow the local AGENTS.md. You are the sole implementer. Deliver your finished main.py here in one turn, without asking for feedback. In your final answer list which local skill files you actually read.' You are only coordinating. Do not design, edit, give feedback, inspect other directories or start additional agents. Wait for the agent to finish and relay its result including its agent id. If delegation fails report the failure."""
    cmd=[exe,'exec','--json','--skip-git-repo-check','-s','workspace-write','-C',str(work),'-']
    env=os.environ.copy()
    env['PYTHONUTF8']='1'
    start=time.monotonic()
    print('Starting',lab,flush=True)
    with (lab/'events.jsonl').open('xb') as out, (lab/'stderr.txt').open('xb') as err:
        proc=subprocess.run(cmd,input=prompt.encode(),cwd=work,stdout=out,stderr=err,env=env,timeout=1200)
    result={'exit':proc.returncode,'seconds':round(time.monotonic()-start,2),'main':sha(work/'main.py') if (work/'main.py').exists() else None}
    (lab/'finish.json').write_text(json.dumps(result))
    print(lab.name,result,flush=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--exe',default=shutil.which('codex.exe'))
    p.add_argument('--batch',default=datetime.now().strftime('%Y%m%d-%H%M%S'))
    p.add_argument('--prepare-only',action='store_true')
    args=p.parse_args()
    if not args.batch.replace('-','').isalnum(): p.error('Invalid batch')
    workspaces=[prepare(args.batch,k,v) for k,v in GROUPS.items()]
    print(workspaces[0].parents[1],flush=True)
    if not args.prepare_only:
        print(subprocess.check_output([args.exe,'--version']).decode().strip(),flush=True)
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            results=list(pool.map(lambda path:execute(path,args.exe),workspaces))
        if not all(r['main'] and not r['exit'] for r in results): sys.exit(1)
