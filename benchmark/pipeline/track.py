"""Reconstruct reference-relative optical flow for all recorded frames."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,json,csv,hashlib
import cv2,numpy as np
from markers import Grid
cv2.setNumThreads(1)
here=Path(__file__).resolve().parent
out=here.parent
source=out.parent
(out/'qc').mkdir(exist_ok=True)
def table(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def track(p):
    meta=json.loads((p/'metadata.json').read_text('utf8'))
    assert not meta['config']['mock'] and meta['status']=='complete'
    code=p.parent.name.split('_')[0]
    cache=out/'qc'/f'{code}.npz'
    if cache.exists():return code+' cached'
    def im(path):
        data=(p/path).read_bytes()
        fr=cv2.imdecode(np.frombuffer(data,np.uint8),1)
        assert fr.shape==(480,640,3)
        return fr,hashlib.sha256(data).hexdigest()
    ref,rhash=im('reference.png')
    g=Grid(ref);rows=table(p/'camera_frames.csv')
    D=[];S=[];sha=[]
    for x in rows:
        assert x['valid']=='1'
        pic,dig=im(x['file'])
        vec,score=g.track(pic)
        D.append(vec);S.append(score);sha.append(dig)
    D=np.array(D);S=np.array(S)
    np.savez_compressed(cache,D=D,S=S,centers=g.centers,sha=sha,ref_sha=rhash)
    return (code,len(rows),len(g.templates),np.isnan(D[:,:,0]).sum(),np.nanmax(np.linalg.norm(D,axis=-1)),S.min(),np.nanmax(np.linalg.norm(np.diff(D,axis=0),axis=-1)))
if __name__=='__main__':
    (out/'qc').mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(4) as pool:
        jobs=[pool.submit(track,p) for p in sorted(source.glob('[0-9][0-9]_*/UR_*'))]
        assert len(jobs)==15
        for job in jobs:print(job.result(),flush=True)
