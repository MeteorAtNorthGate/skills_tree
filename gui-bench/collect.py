"""Freeze first deliveries and render them in identical conditions. Inspect submitted Python before running."""
import argparse, hashlib, json, os, shutil, struct, subprocess, sys
from pathlib import Path
from datetime import datetime, timedelta
from PyQt6.QtCore import QT_VERSION_STR, PYQT_VERSION_STR

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def jsonl(p):
    for line in p.read_text(encoding='utf-8').splitlines():
        if line:
            yield json.loads(line)

def trace(lab, child, names, parent):
    # Only these benchmark child IDs. Do not copy raw conversations or hidden content.
    stamp = datetime.fromtimestamp((lab/'events.jsonl').stat().st_mtime)
    home=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'sessions'
    logs=[f for delta in (0,-1,1) for f in (home/(stamp+timedelta(days=delta)).strftime('%Y/%m/%d')).glob('*-'+child+'.jsonl')]
    if len(logs)!=1:
        return {'log':'unavailable'}
    state={'images_seen':0,'listed':[], 'body_seen':[], 'turns':0}
    parent_log=next(logs[0].parent.glob('*-'+parent+'.jsonl'),None)
    if parent_log:
        for event in jsonl(parent_log):
            p=event['payload']
            if event['type']=='response_item' and p.get('name','').endswith('spawn_agent'):
                state['fork_turns']=json.loads(p['arguments']).get('fork_turns','unknown')
    for event in jsonl(logs[0]):
        p=event['payload']
        if event['type']=='turn_context':
            state.update(model=p.get('model'),effort=p.get('effort'))
        if event['type']=='event_msg' and p.get('type')=='task_started':
            state['turns']+=1
        if event['type']!='response_item': continue
        if p.get('type')=='message' and p.get('role')=='developer':
            for name in names:
                if name in str(p) and name not in state['listed']:state['listed'].append(name)
        if p.get('type') not in ('custom_tool_call_output','function_call_output'):continue
        output=p.get('output',[])
        if isinstance(output,list):
            state['images_seen']+=sum(z.get('type') in ('input_image','image') for z in output if isinstance(z,dict))
        text=str(output)
        for name in names:
            lines=(lab/'app'/'.agents'/'skills'/name/'SKILL.md').read_text(encoding='utf-8').strip().splitlines()
            # Look for two distinct fragments from the body, not a filename or a self-report.
            if lines[-1][:22] in text and lines[6][:18] in text and name not in state['body_seen']:
                state['body_seen'].append(name)
    return state

def collect(lab, dest):
    info=json.loads((lab/'manifest.json').read_text())
    finish=json.loads((lab/'finish.json').read_text())
    assert finish['exit']==0 and finish['main']
    work=lab/'app'
    assert sha(work/'main.py')==finish['main']
    assert all(sha(work/k)==v for k,v in info['inputs'].items())
    events=list(jsonl(lab/'events.jsonl'))
    calls=[e['item'] for e in events if e['type']=='item.completed' and e['item'].get('tool')=='spawn_agent']
    assert len(calls)==1 and len(calls[0]['receiver_thread_ids'])==1
    child=calls[0]['receiver_thread_ids'][0]
    info.update(finish,parent=calls[0]['sender_thread_id'],child=child,
                trace=trace(lab,child,info['skills'],calls[0]['sender_thread_id']),qt=QT_VERSION_STR,pyqt=PYQT_VERSION_STR)
    dest.mkdir(parents=True,exist_ok=False)
    for name in ['main.py','fixture.py','brief.txt','capture.py','AGENTS.md']:
        # Store the exact instructions as text so the archive cannot register new project rules.
        shutil.copyfile(work/name,dest/('instructions.txt' if name=='AGENTS.md' else name))
    for name in info['skills']:
        shutil.copyfile(work/'.agents'/'skills'/name/'SKILL.md',dest/(name+'.md'))
    env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'}
    # Qt's default 800 px virtual desktop can push a screen-clamped popup away
    # from its button. Start an identical 1920 x 1080 desktop for all deliveries.
    screen={'name':'Desktop','x':0,'y':0,'width':1920,'height':1080,'logicalDpi':96,'devicePixelRatio':1.0}
    (dest/'screen.json').write_text(json.dumps({'screens':[screen]}))
    info['screen']=screen
    render="""import runpy
from PyQt6.QtWidgets import QApplication
app=QApplication(['bench','-platform','offscreen:configfile=screen.json'])
assert app.primaryScreen().size().width()==1920
runpy.run_path('capture.py',run_name='__main__')
"""
    env['QT_SCALE_FACTOR']='1'
    run=subprocess.run([sys.executable,'-c',render,'.'],cwd=dest,env=env,timeout=40,
                       capture_output=True,encoding='utf-8',errors='replace')
    print(dest,run.stdout,run.stderr[:520],flush=True)
    run.check_returncode()
    info['images']={}
    for name in ('main','calendar','narrow'):
        path=dest/(name+'.png')
        info['images'][name]={'sha256':sha(path),'size':struct.unpack('>II',path.read_bytes()[16:24])}
    assert sha(dest/'main.py')==finish['main']
    assert info['images']['main']!=info['images']['calendar']
    print(info['trace'],flush=True)
    (dest/'audit.json').write_text(json.dumps(info,indent=2,ensure_ascii=False),encoding='utf-8')
    return info
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('batch',type=Path,help='Directory with case folders 01, 02, 03')
    p.add_argument('output',type=Path)
    p.add_argument('--cases',nargs='+',default=['01','02','03'],choices=['01','02','03'])
    a=p.parse_args()
    records=[collect(a.batch/c,a.output/c) for c in a.cases]
    assert len({x['child'] for x in records})==len(records)==len({x['parent'] for x in records})
    assert all(x['inputs']==records[0]['inputs'] for x in records)
