"""Log per-writer jobs. Durations are wall-clock intervals, never speedups."""
import argparse
import datetime as dt
import json
import os
from pathlib import Path
from collections import Counter
import sys
import re

def absolute(value, write=False):
    raw=Path(value)
    if not raw.is_absolute():
        raise ValueError('Absolute paths required')
    path=raw.resolve()
    if not path.parent.is_dir():
        raise ValueError('Create the parent folder first')
    if write:
        if os.name=='nt' and (raw.drive.upper()!='D:' or path.drive.upper()!='D:'):
            raise ValueError('Choose a D-drive log')
        if raw!=path or path.suffix.lower()!='.jsonl' or (path.exists() and path.stat().st_nlink!=1):
            raise ValueError('Use a dedicated JSONL log without links')
    return path

def stamp(s):
    value=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
    if value.tzinfo is None:raise ValueError('Timezone missing')
    return value.timestamp()

def collect(logs):
    opened={};finished=[];seen=set()
    for f in logs:
        with absolute(f).open(encoding='utf-8-sig') as r:
            for ln in r:
                if not ln.strip():continue
                v=json.loads(ln);key=v['id'];ts=stamp(v['at'])
                if v['event']=='start':
                    if key in seen:raise ValueError('Repeated job id '+key)
                    seen.add(key);opened[key]=(v['stage'],ts,str(f))
                elif v['event']=='finish':
                    if key not in opened:raise ValueError('Missing start for '+key)
                    stage,start,origin=opened.pop(key)
                    if origin!=str(f) or ts<start:raise ValueError('Invalid pairing for '+key)
                    if v.get('status') not in ('ok','failed','cancelled','blocked'):raise ValueError('Status missing')
                    if v['status']=='ok' and not v.get('evidence'):raise ValueError('No evidence path')
                    finished.append((key,stage,start,ts,v['status']))
                else:raise ValueError('Unknown event')
    return opened,finished,seen

def stats(rows):
    edges=sorted([(start,1) for _,_,start,end,_ in rows if end>start]+[(end,-1) for _,_,start,end,_ in rows if end>start])
    active=peak=0;last=union=0.
    for t,change in edges:
        if active:union+=t-last
        active+=change
        peak=max(peak,active);last=t
    return dict(sum_s=round(sum(e-b for _,_,b,e,_ in rows),3),union_s=round(union,3),peak=peak,
                status=dict(Counter(x[4] for x in rows)))

def report(paths):
    pending,done,_=collect(paths)
    return dict(completed_intervals=stats(done),
                by_stage={s:stats([x for x in done if x[1]==s]) for s in sorted({x[1] for x in done})},
                open={k:{'stage':v[0],'file':v[2]} for k,v in pending.items()},
                note='Open jobs are excluded. Coverage and overlap are not time saved.')

def token(value):
    if not re.fullmatch(r'[\w.-]{1,72}',value):raise argparse.ArgumentTypeError('Use a short non-secret job label')
    return value
def main():
    ap=argparse.ArgumentParser()
    sub=ap.add_subparsers(dest='command',required=True)
    for action in ['start','finish']:
        c=sub.add_parser(action);c.add_argument('log');c.add_argument('--id',type=token,required=True)
        if action=='start':c.add_argument('--stage',type=token,required=True)
        else:
            c.add_argument('--status',choices=['ok','failed','cancelled','blocked'],required=True)
            c.add_argument('--evidence')
    sub.add_parser('report').add_argument('logs',nargs='+')
    a=ap.parse_args()
    if a.command=='report':
        print(json.dumps(report(a.logs),ensure_ascii=False,indent=2));return
    f=absolute(a.log,True)
    pending,_,seen=collect([f]) if f.exists() else ({},[],set())
    now=dt.datetime.now(dt.timezone.utc)
    v=dict(event=a.command,id=a.id,at=now.isoformat(timespec='milliseconds'))
    if a.command=='start':
        if a.id in seen:raise ValueError('Use a new attempt id')
        v['stage']=a.stage
    else:
        if a.id not in pending:raise ValueError('No matching active job')
        if stamp(v['at'])<pending[a.id][1]:raise ValueError('Clock moved backwards')
        v['status']=a.status
        if a.evidence:
            proof=absolute(a.evidence)
            if proof==f or not proof.is_file() or not proof.stat().st_size:raise ValueError('Missing/empty output')
            v['evidence']=str(proof)
        elif a.status=='ok':raise ValueError('A successful job needs --evidence')
    line=json.dumps(v,ensure_ascii=False)+'\n'
    if f.exists() and f.stat().st_size:
        with f.open('rb') as h:
            h.seek(-1,2)
            if h.read(1)!=b'\n':line='\n'+line
    with absolute(f,True).open('a',encoding='utf-8',newline='\n') as h:
        h.write(line);h.flush();os.fsync(h.fileno())
    print(line.strip())
if __name__=='__main__':
    try:main()
    except (ValueError,KeyError,OSError) as err:sys.exit(str(err))
