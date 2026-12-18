"""Local review board. Start with python -B studio.py /path/to/studio.json."""
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, unquote
import argparse, json, mimetypes, re, os, threading, secrets, http.client

HERE = Path(__file__).resolve().parent
TYPES = {'.jpg','.png','.webp','.jpeg','.mp4','.webm','.mov','.wav','.mp3','.m4a','.ogg'}
LOCK = threading.Lock()

def child(root, rel):
    p = (root / rel).resolve()
    if root not in p.parents or p != root / rel:
        raise ValueError("Outside project or linked file")
    return p

def save(path, data):
    tmp = path.with_name('.' + secrets.token_hex(12))
    with tmp.open('x',encoding='utf8') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
    os.replace(tmp,path)

class Project:
    def __init__(self,path):
        self.path=path.resolve(strict=True)
        self.root=self.path.parent
        self.spec=json.loads(self.path.read_text('utf-8-sig'))
        self.file=child(self.root,self.path.stem+'.review.json')
        self.imports=child(self.root,self.path.stem+'.media')
        self.ids={x['id'] for x in self.spec['rows']}
        if not self.ids or len(self.ids)!=len(self.spec['rows']): raise ValueError("Invalid ids")
        self.assets={self.spec['film']}
        self.assets.update(x['file'] for x in self.spec['assets'])
        self.assets.update(x['pic'] for x in self.spec['rows'] if x.get('pic'))
        self.assets.update(x['pic'] for x in self.spec['assets'] if x.get('pic'))
        for item in self.assets: child(self.root,item)

    def read(self):
        data=json.loads(self.file.read_text('utf8')) if self.file.exists() else {
            'version':self.spec['version'],'rev':0,'notes':{},'layout':{},'events':[],'imports':[]}
        if data['version']!=self.spec['version']: raise ValueError('Different film version')
        return data

    def media(self,name):
        if name not in self.assets and name not in {x['file'] for x in self.read()['imports']}:
            raise ValueError('Not registered')
        path=child(self.root,name)
        if path.suffix.lower() not in TYPES or not path.is_file(): raise ValueError('Not media')
        return path

    def update(self,d):
        old=self.read()
        if d['version']!=old['version'] or d['rev']!=old['rev']: raise FileExistsError()
        if not set(d['notes'])<=self.ids or not set(d['layout'])<=self.ids: raise ValueError()
        if d['events'][:len(old['events'])]!=old['events']: raise ValueError('History cannot be removed')
        d['imports']=old['imports']
        d['rev']+=1
        if old['rev']:
            hist=child(self.root,self.path.stem+'.history')
            hist.mkdir(exist_ok=True)
            save(hist/(str(old['rev'])+'.json'),old)
        save(self.file,d)
        return d

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def answer(self,code,data):
        raw=json.dumps(data,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header('Content-Type','application/json;charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def allowed(self):
        return self.headers.get('Host')==self.server.host

    def do_GET(self):
        if not self.allowed(): return self.send_error(403)
        p=self.server.project
        route=unquote(urlsplit(self.path).path)
        try:
            if route=='/data':
                with LOCK: return self.answer(200,dict(project=p.spec,state=p.read()))
            if route in ['/','/board.js','/style.css']:
                file=HERE/('index.html' if route=='/' else route[1:])
            elif route.startswith('/media/'): file=p.media(route[7:])
            else: return self.send_error(404)
            total=file.stat().st_size
            first,last=0,total-1
            r=self.headers.get('Range')
            if r:
                m=re.fullmatch(r'bytes=(\d+)-(\d*)',r)
                if not m: return self.send_error(416)
                first=int(m[1])
                if m[2]: last=min(last,int(m[2]))
                if first>last:return self.send_error(416)
            self.send_response(206 if r else 200)
            if r:self.send_header('Content-Range',f'bytes {first}-{last}/{total}')
            self.send_header('Accept-Ranges','bytes')
            self.send_header('Content-Type',mimetypes.guess_type(file.name)[0] or 'application/octet-stream')
            self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'")
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length',str(last-first+1))
            self.end_headers()
            with file.open('rb') as f:
                f.seek(first)
                left=last-first+1
                while left:
                    chunk=f.read(min(left,262144))
                    if not chunk:break
                    self.wfile.write(chunk)
                    left-=len(chunk)
        except (ConnectionError,BrokenPipeError): pass
        except (ValueError,OSError):self.send_error(404)

    def do_POST(self):
        if not self.allowed() or self.headers.get('Origin')!='http://'+self.server.host or self.headers.get('X-Review')!='1':
            return self.send_error(403)
        p=self.server.project
        try:
            n=int(self.headers.get('Content-Length','0'))
            if self.path=='/save' and 0<n<=8000000:
                d=json.loads(self.rfile.read(n))
                with LOCK:return self.answer(200,p.update(d))
            if self.path=='/import' and 0<n<=1024**3:
                name=Path(unquote(self.headers['X-Name'])).name
                ext=Path(name).suffix.lower()
                if ext not in TYPES:raise ValueError()
                folder=child(p.root,p.imports.name)
                folder.mkdir(exist_ok=True)
                path=child(p.root,folder.name+'/'+secrets.token_hex(12)+ext)
                with path.open('xb') as f:
                    while n:
                        chunk=self.rfile.read(min(n,262144))
                        if not chunk: raise ValueError()
                        f.write(chunk)
                        n-=len(chunk)
                with LOCK:
                    d=p.read()
                    d['imports'].append(dict(file=path.relative_to(p.root).as_posix(),name=name))
                    d['rev']+=1
                    save(p.file,d)
                    return self.answer(200,d)
            self.send_error(400)
        except FileExistsError:self.answer(409,{'error':'version conflict'})
        except (KeyError,ValueError,OSError,TypeError):self.answer(400,{'error':'invalid data'})

def serve(project,port):
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    server.host='127.0.0.1:'+str(server.server_port)
    server.project=project
    return server

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--port',type=int,default=47865)
    parser.add_argument('--tasks',action='store_true')
    parser.add_argument('--reply',nargs=2,metavar=('CUE','UTF8_FILE'))
    args=parser.parse_args()
    project=Project(args.manifest)
    if args.reply:
        cue,filename=args.reply
        if cue not in project.ids:raise ValueError('Unknown cue')
        url='127.0.0.1:'+str(args.port)
        client=http.client.HTTPConnection(url,timeout=10)
        client.request('GET','/data')
        payload=json.loads(client.getresponse().read())
        d=payload['state']
        if payload['project']!=project.spec:raise ValueError('Wrong project')
        from datetime import datetime,timezone
        d['events'].append(dict(id=cue,kind='Codex 回复',text=Path(filename).read_text('utf-8-sig'),
            date=datetime.now(timezone.utc).isoformat()))
        client.request('POST','/save',json.dumps(d),{'X-Review':'1','Origin':'http://'+url})
        res=client.getresponse()
        if res.status!=200:raise ValueError('Save rejected. Read latest revision.')
        print(json.loads(res.read())['rev'])
    elif args.tasks:
        d=project.read()
        print(json.dumps({'version':d['version'],'rev':d['rev'],'notes':d['notes'],'events':d['events']},ensure_ascii=False,indent=2))
    else:
        with serve(project,args.port) as s:
            print('http://'+s.host,flush=True)
            s.serve_forever()
