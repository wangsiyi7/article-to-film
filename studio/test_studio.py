import unittest
from pathlib import Path
import tempfile
import threading
import http.client
import json
from studio import Project, save, serve

class LocalTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d=Path(tmp.name).resolve()
        (d/'clip.mp4').write_bytes(b'abcdef')
        save(d/'board.json',dict(version='test1',film='clip.mp4',rows=[dict(id='A')],assets=[]))
        srv=self.srv=serve(Project(d/'board.json'),0)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        self.h={'Origin':'http://'+srv.host,'X-Review':'1'}
    def req(self,url,body=None,**kw):
        c=http.client.HTTPConnection(self.srv.host,timeout=3)
        c.request('GET' if body is None else 'POST',url,body,kw)
        r=c.getresponse()
        res=r.status,r.read()
        c.close()
        return res
    def test_read_and_import(self):
        self.assertEqual(self.req('/media/clip.mp4',Range='bytes=1-3'),(206,b'bcd'))
        self.assertEqual(self.req('/media/board.json')[0],404)
        self.assertEqual(self.req('/media/../clip.mp4')[0],404)
        self.assertEqual(self.req('/save','{}')[0],403)
        self.assertEqual(self.req('/import',b'x',**self.h,**{'X-Name':'x.html'})[0],400)
        code,s=self.req('/import',b'original',**self.h,**{'X-Name':'x.mp4'})
        self.assertEqual(code,200)
        self.assertEqual(self.req('/media/'+json.loads(s)['imports'][0]['file']),(200,b'original'))
    def test_conflict(self):
        state=json.loads(self.req('/data')[1])['state']
        state['notes']['A']={'note':'一条意见'}
        self.assertEqual(self.req('/save',json.dumps(state),**self.h)[0],200)
        self.assertEqual(self.req('/save',json.dumps(state),**self.h)[0],409)
        state['rev']=1
        state['version']='other'
        self.assertEqual(self.req('/save',json.dumps(state),**self.h)[0],409)
        self.assertEqual(json.loads(self.req('/data')[1])['state']['notes'],state['notes'])
if __name__=='__main__': unittest.main()
