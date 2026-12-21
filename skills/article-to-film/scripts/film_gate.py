"""Offline evidence integrity guard. An exit code of 0 is not an aesthetic verdict."""
import argparse,datetime,hashlib,json,os,re,sys
from pathlib import Path

class Reject(ValueError):
    pass

def must(condition,why):
    if not condition:
        raise Reject(why)

def hash_file(f):
    with f.open('rb') as h:
        return hashlib.file_digest(h,'sha256').hexdigest()

def no_dupes(pairs):
    d={}
    for k,v in pairs:
        must(k not in d,'duplicate field: '+k)
        d[k]=v
    return d

def verify(path):
    path=Path(path)
    must(path.is_absolute() and path==path.resolve(strict=True),'absolute local review path required')
    must(os.name!='nt' or path.drive.upper()=='D:','review must be on D:')
    home=path.parent
    doc=json.loads(path.read_text('utf-8-sig'),object_pairs_hook=no_dupes)
    must(type(doc) is dict,'object required')
    def field(o,key):
        v=o.get(key)
        must(isinstance(v,str) and v.strip() and v.strip().casefold() not in {'tbd','unknown','todo','null','pending','待定','未定','-','n/a'},'missing '+key)
        return v.strip()
    for key in ('project_id','director','scope','version'):
        field(doc,key)
    scope=doc['scope']
    must(scope in ('trial','final'),'scope must be trial or final')
    def evidence(items):
        must(type(items) is list and items,'missing evidence')
        results=[]
        for it in items:
            must(type(it) is dict,'invalid evidence record')
            s=field(it,'path')
            rel=Path(s)
            must(not rel.is_absolute() and not rel.drive and '..' not in rel.parts and ':' not in s and not s.startswith(('\\','/')),'outside project')
            f=home/rel
            must(f==f.resolve(strict=True) and home in f.parents and f!=path and f.is_file() and f.stat().st_size>0,'empty or unsafe evidence')
            must(f.stat().st_nlink==1 and not any(getattr(a.stat(follow_symlinks=False),'st_file_attributes',0)&1024 for a in [f,*f.parents]),'linked evidence')
            must(re.fullmatch('[0-9a-f]{64}',field(it,'sha256')) and hash_file(f)==it['sha256'],'hash mismatch: '+s)
            results.append(it['sha256'])
        return results
    gates=doc.get('gates')
    must(type(gates) is list and len(gates)==7,'seven gates required for a released trial or final')
    seen=set()
    fingerprints=set()
    for record in gates:
        k=field(record,'id')
        must(k in list('ABCDEFG') and k not in seen,'duplicate or invalid gate')
        seen.add(k)
        must(field(record,'reviewer').casefold()!=field(record,'owner').casefold(),k+' self review')
        must(record.get('status')=='VERIFIED' and record.get('version')==doc['version'],k+' unfinished or stale')
        required={'A':'literary_map','B':'asset_manifest','C':'geometry','D':'lookdev','E':'continuity','F':'screening','G':'technical'}
        must(any(x.get('kind')==required[k] for x in record.get('evidence',[])),k+' missing '+required[k])
        marks=tuple(sorted(evidence(record['evidence'])))
        must(marks not in fingerprints,'same evidence reused for multiple gates')
        fingerprints.add(marks)
    issues=doc.get('issues')
    must(type(issues) is list,'issues list required')
    for issue in issues:
        field(issue,'id')
        severity=field(issue,'severity')
        must(severity in ('BLOCKER','MAJOR','MINOR','NOTE'),'invalid severity')
        if severity in ('BLOCKER','MAJOR'):
            must(issue.get('status')=='CLOSED','unresolved '+severity)
            must(field(issue,'reviewer').casefold()!=field(issue,'owner').casefold(),'self-closed issue')
            must(issue.get('version')==doc['version'],'stale fix')
            must(len(set(evidence(issue.get('evidence'))))>=2,'before and after required')
    must(doc.get('asset_mode') in ('cg','hybrid','footage'),'declare asset_mode')
    if doc['asset_mode']=='footage':
        must('geometry' not in doc,'footage must omit geometry; declare cg or hybrid for 3D assets')
    if doc['asset_mode'] in ('cg','hybrid'):
        tests=doc.get('geometry')
        must(isinstance(tests,list) and tests,'no asset audits')
        asset_ids=set()
        for asset in tests:
            key=field(asset,'id').casefold()
            must(key not in asset_ids,'duplicate CG asset id')
            asset_ids.add(key)
            must(asset.get('version')==doc['version'],'asset audit out of date')
            for key,required in [('views',set(map(str,range(0,360,45)))|{'top','bottom','hero','risk'}),('passes',{'final','raw','clay','wire','normal','base_color','roughness','depth','light'})]:
                group=asset.get(key,{})
                must(required<=set(group),'missing '+key)
                marks=evidence([group[k] for k in required])
                must(len(set(marks))==len(required),'identical '+key)
            if asset.get('animated') is not False:
                poses=asset.get('motion',{})
                keys=['start','deform','before','contact','release','end']
                must(set(keys)<=set(poses),'missing motion')
                marks=evidence([poses[k] for k in keys])
                must(len(set(marks))==len(keys),'motion hashes must be distinct')
    result = dict(project=doc['project_id'], scope=scope, version=doc['version'],
                  evidence='VERIFIED', art_approval='REQUIRES_INDEPENDENT_HUMAN_OR_VISUAL_REVIEW')
    if scope == 'final':
        result['after_independent_acceptance'] = {
            'stage': 'L11',
            'protocol': 'references/protocols/10-shot-handbook.md',
            'action': 'Design and prepare the film-specific handbook unless excluded by scope.',
            'publication': 'Check current or applicable standing authorization for the target.',
        }
    return result

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('review',type=Path)
    a=ap.parse_args()
    try:
        print(json.dumps(verify(a.review),ensure_ascii=False))
    except (ValueError,OSError,TypeError,KeyError,AttributeError,RuntimeError) as err:
        print(json.dumps({'evidence':'BLOCKED','error':str(err)},ensure_ascii=False))
        sys.exit(2)

