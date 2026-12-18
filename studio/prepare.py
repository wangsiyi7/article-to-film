"""Prepare a portable local film board from a movie and optional [in, out, text] JSON."""
from pathlib import Path
import argparse, subprocess, json, hashlib
from studio import save, child

def prepare(movie,dialog=None,ffmpeg='ffmpeg',ffprobe='ffprobe'):
    film=movie.resolve(strict=True)
    folder=film.parent
    dest=child(folder,film.stem+'.studio.json')
    if dest.exists():raise FileExistsError(dest)
    dur=float(subprocess.check_output([ffprobe,'-v','error','-show_entries','format=duration','-of','csv=p=0',str(film)]))
    records=json.loads(dialog.read_text('utf-8-sig')) if dialog else [
        [t,min(t+8,dur),'镜头 '+str(i+1)] for i,t in enumerate(range(0,int(dur+0.99999),8))]
    rows=[]
    if not records:raise ValueError('No time range')
    for i,(a,b,text) in enumerate(records,1):
        if not (0<=a<b<=dur+.05) or not isinstance(text,str):raise ValueError('Invalid cue '+str(i))
        rows.append(dict(id=f'C{i:03}',a=a,b=b,text=text))
    with film.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    thumbnails=child(folder,film.stem+'.stills')
    thumbnails.mkdir(exist_ok=True)
    for row in rows:
        pic=child(thumbnails,row['id']+'.jpg')
        subprocess.run([ffmpeg,'-v','error','-nostdin','-n','-ss',str((row['a']+row['b'])/2),'-i',str(film),'-frames:v','1','-vf','scale=420:-2',str(pic)],check=True)
        if pic.exists():row['pic']=pic.relative_to(folder).as_posix()
    save(dest,dict(title=movie.stem,version=digest,film=film.name,assets=[],rows=rows,events=[]))
    return dest

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('movie',type=Path)
    p.add_argument('--dialog',type=Path)
    a=p.parse_args()
    print(prepare(a.movie,a.dialog))
