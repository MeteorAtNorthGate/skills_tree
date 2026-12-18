"""Build a portable blind comparison, with no browser or network dependency."""
import argparse,base64,hashlib,json,random
from pathlib import Path

def build(source,dest):
    cards=[]
    notes=source/'notes.json'
    comments=json.loads(notes.read_text(encoding='utf-8')) if notes.exists() else {}
    for case,title in [('01','默认环境'),('02','GUI 总则'),('03','GUI 总则 + 薄樱毛玻璃')]:
        path=source/case
        record=json.loads((path/'audit.json').read_text(encoding='utf-8'))
        assert record['case']==case
        assert hashlib.sha256((path/'main.py').read_bytes()).hexdigest()==record['main']
        images={}
        for name,meta in record['images'].items():
            data=(path/(name+'.png')).read_bytes()
            assert hashlib.sha256(data).hexdigest()==meta['sha256']
            images[name]='data:image/png;base64,'+base64.b64encode(data).decode()
        cards.append(dict(label=title,record=record,pics=images,note=comments.get(case,'')))
    assert len({x['record']['parent'] for x in cards})==len({x['record']['child'] for x in cards})==3
    assert all(x['record']['inputs']==cards[0]['record']['inputs'] for x in cards)
    random.Random(26).shuffle(cards)
    bundle=dict(cards=cards,brief=(source/'01/brief.txt').read_text(encoding='utf-8'),summary=comments.get('summary',''))
    html=Path(__file__).with_name('compare.html').read_text(encoding='utf-8')
    dest.write_text(html.replace('/*DATA*/null',json.dumps(bundle,ensure_ascii=False).replace('<',r'\u003c')),encoding='utf-8')
    print(dest,dest.stat().st_size)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path)
    p.add_argument('output',type=Path)
    a=p.parse_args()
    build(a.source,a.output)
