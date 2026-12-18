"""Collect the official-skill runs and assemble a five-way visual comparison."""
import argparse
import base64
import json
import os
import random
import re
from datetime import datetime, timedelta
from pathlib import Path

from collect import collect, jsonl, sha
from official import PLUGINS, entry

def check_read(lab, record):
    plugin=record['official']
    name=plugin['name']
    path=entry(name,plugin['version'])
    assert sha(path)==plugin['sha256'], 'Installed skill changed after launch'
    stamp=datetime.fromtimestamp((lab/'events.jsonl').stat().st_mtime)
    logs=Path(os.environ.get('CODEX_HOME',Path.home()/'.codex'))/'sessions'
    paths=[p for d in (0,-1,1) for p in (logs/(stamp+timedelta(days=d)).strftime('%Y/%m/%d')).glob('*-'+record['child']+'.jsonl')]
    assert len(paths)==1, 'Missing benchmark child log'
    first_cmd=None
    first_response=None
    seen=set()
    listed=False
    for row in jsonl(paths[0]):
        if row['type']!='response_item': continue
        p=row['payload']
        if p.get('role')=='developer' and f'/{name}/SKILL.md' in str(p):
            listed=True
        if p.get('type') in ('custom_tool_call','function_call'):
            command=p.get('input',p.get('arguments','')).replace('\\','/')
            if first_cmd is None:first_cmd=command
            for match in re.findall(r'[\w./-]+\.md\b',command):
                target=match.split('/skills/'+name+'/')[-1]
                if target!='SKILL.md' and '..' not in target and not target.startswith('/') and (path.parent/target).is_file():
                    seen.add(target)
        if first_response is None and p.get('type') in ('custom_tool_call_output','function_call_output'):
            out=p.get('output','')
            first_response='\n'.join(x.get('text','') for x in out if isinstance(x,dict)) if isinstance(out,list) else str(out)
    assert first_cmd and f'/{name}/SKILL.md' in first_cmd
    expected=path.read_text(encoding='utf8').strip().splitlines()
    start=first_response.index('---\nname: '+name)
    received=first_response[start:].strip().splitlines()[:len(expected)]
    # Windows shell transport may mangle Unicode punctuation. Compare every
    # line's English words and digits and preserve the raw mismatch count.
    def words(s):
        return re.findall('[a-zA-Z]{2,}|[0-9]+',s)
    assert len(expected)==len(received) and all(words(a)==words(b) for a,b in zip(expected,received))
    record['trace'].update(listed=[name] if listed else [],body_seen=[name],
                           first_tool_read=True,skill_lines=len(expected),
                           lines_differing=sum(a!=b for a,b in zip(expected,received)),
                           extra_reference_calls=sorted(seen))
    assert record['trace']['turns']==1 and record['trace']['fork_turns']=='none'
    return record

def freeze(batch, dest, cases):
    for case in cases:
        work=batch/case
        out=dest/case
        r=collect(work,out)
        check_read(work,r)
        r['cli']=r['cli'].removeprefix('codex-cli ')
        r['date']=datetime.fromtimestamp((work/'events.jsonl').stat().st_mtime).date().isoformat()
        (out/'audit.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf8')
        print(case,r['trace'])

def report(first, second, dest):
    cards=[]
    notes=json.loads((second/'notes.json').read_text(encoding='utf8'))
    old=json.loads((first/'notes.json').read_text(encoding='utf8'))
    titles={'01':'基线 · 仅预览工具','02':'GUI 总则','03':'总则 + 薄樱毛玻璃',
            '04':'官方 visualize','05':'官方 sites'}
    for case,title in titles.items():
        source=(second if case in PLUGINS else first)/case
        audit=json.loads((source/'audit.json').read_text(encoding='utf8'))
        assert audit['case']==case
        assert sha(source/'main.py')==audit['main']
        assert all(sha(source/name)==digest for name,digest in audit['inputs'].items())
        if case in PLUGINS:
            assert audit['trace']['body_seen']==[PLUGINS[case][0]]
        pics={}
        for name,info in audit['images'].items():
            p=source/(name+'.png')
            assert sha(p)==info['sha256']
            pics[name]='data:image/png;base64,'+base64.b64encode(p.read_bytes()).decode()
        note=notes[case] if case in PLUGINS else old[case].split('绘图区占比')[0]
        cards.append(dict(label=title,record=audit,pics=pics,note=note))
    records=[c['record'] for c in cards]
    assert len(set([r[k] for r in records for k in ('parent','child')]))==10
    for r in records:
        assert all(r[k]==records[0][k] for k in ('cli','qt','pyqt','inputs','screen'))
        assert all(r['trace'][k]==records[0]['trace'][k] for k in ('model','effort','turns','fork_turns'))
    rng=random.Random(220)
    group=[cards[i] for i in [0,3,4]]
    rng.shuffle(group)
    others=cards[1:3]
    rng.shuffle(others)
    bundle={'cards':group+others,'brief':(first/'01/brief.txt').read_text(encoding='utf8'),
            'notes':notes}
    template=Path(__file__).with_name('official_compare.html').read_text(encoding='utf8')
    assert template.count('/*DATA*/null')==1
    text=json.dumps(bundle,ensure_ascii=False).replace('<',r'\u003c')
    dest.write_text(template.replace('/*DATA*/null',text),encoding='utf8')
    print('Verified five deliveries, 15 PNGs and identical inputs. Wrote',dest)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    commands=parser.add_subparsers(dest='action',required=True)
    capture=commands.add_parser('collect')
    capture.add_argument('batch',type=Path)
    capture.add_argument('output',type=Path)
    capture.add_argument('--cases',nargs='+',choices=list(PLUGINS),default=list(PLUGINS))
    render=commands.add_parser('report')
    render.add_argument('first',type=Path)
    render.add_argument('second',type=Path)
    render.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.action=='collect': freeze(args.batch,args.output,args.cases)
    else: report(args.first,args.second,args.output)
