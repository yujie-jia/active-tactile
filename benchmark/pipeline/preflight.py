"""Package preflight audit and uniformly masked exact scorer inputs."""
from pathlib import Path
import csv,json,hashlib,collections,sys,shutil,os,zipfile
import numpy as np
from PIL import Image
root=Path(__file__).resolve().parents[1]
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def read(p):
    with p.open(encoding='utf-8-sig') as fp:return list(csv.DictReader(fp))
def save(p,rows):
    with p.open('w',encoding='utf-8') as fp:
        w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
qc=[]
for f in sorted((root/'samples').iterdir()):
 code=f.name[:2]
 src=next((root.parent/f.name).glob('UR_*'))
 d=f/'00_协议与质检'
 meta=json.loads((d/'审阅数据.js').read_text('utf8').split('=',1)[1][:-1])
 assert meta['force']
 im=read(d/'逐帧溯源.csv')
 samples=read(d/'拼图索引.csv')
 assert len(samples)==240
 force=read(d/'力与行程质检.csv')
 rr=read(d/'retracked.csv')
 raw=read(src/'camera_frames.csv')
 measured=read(src/'robot.csv')
 times=np.array([int(b['host_time_ns']) for b in measured])
 disp=1000*(json.loads((src/'metadata.json').read_text('utf8'))['reference']['xyz'][2]-np.array([float(b['z']) for b in measured]))
 zf=np.array([float(b['Fz']) for b in measured])
 assert len(raw)==len(read(d/'跟踪质检.csv'))
 for j,x in enumerate(meta['rows']):
    b=x['n']
    obs=[v for v in im if int(v['cycle'])==b]
    ns=np.array([int(v['host_time_ns']) for v in obs])
    ms=np.array(x['ms']);m=np.linalg.norm(x['delta'],axis=2)
    a=force[j];base=float(a['baseline_N'])
    start=round(ns[0]-ms[0]*1e6)
    inds=np.flatnonzero((times>=start-6500000000)&(times<start+7000000000))
    assert np.max(abs(disp[inds]-x['z']))<.000001 and np.max(abs(zf[inds]-base-x['f']))<.000001
    assert len(inds)==len(x['tm']) and 1348<=len(inds)<=1352 and len(obs)==len(ms)==len(x['delta'])
    assert len(x['indices'])==80 and len(set(x['indices']))==80
    assert np.max(abs(ns-times[inds[np.array(x['ix'])]]))<=15e6
    assert m.max()<=10 and min(x['f'])>=-2 and max(x['f'])<=22
    vals=[q for q in samples if int(q['cycle'])==b]
    assert [int(v['frame'])-1 for v in vals]==x['indices']
    qc.append(dict(source_group=code,cycle=b,frames=len(ms),readings=len(inds),hold_frames=len(x['hold']),onset_s=ms[x['on']]/1000,release_s=ms[x['off']]/1000,force_peak_N=max(x['f']),force_hold_N=a['hold_median_N'],baseline_sd_N=a['baseline_std_N'],return_residual_N=a['return_offset_N'],max_shift_px=round(m.max(),6),min_score=min(float(v['min_score']) for v in obs),retracked=sum(q['source_frame'] in {v['source_id'] for v in obs} for q in rr),max_gap_ms=round(np.diff(ms).max(),6),max_match_ms=round(max(abs(ns-times[inds[np.array(x['ix'])]]))/1e6,6),max_target_error_ms=max(abs(float(v['error_ms'])) for v in vals)))
assert len(qc)==45
save(root/'protocol'/'cycles.csv',qc)
print('QC',sum(q['frames'] for q in qc),sum(q['frames'] for q in qc[3:]),max(q['max_gap_ms'] for q in qc),max(q['max_match_ms'] for q in qc),min(q['min_score'] for q in qc))
if '--qc' in sys.argv:sys.exit()
pack=root/'agent';conf=json.loads((root/'protocol'/'freeze.json').read_text())
for rel,expected in conf['hashes'].items():assert sha(root/rel)==expected
hashes=read(pack/'checksums.csv')
for row in hashes:
 file=pack/'assets'/(row['key']+'.jpg')
 assert sha(file)==row['sha256']
 with Image.open(file) as im:assert not im.getexif() and max(im.size)<=1280
trials=[json.loads(z) for z in (pack/'trials.jsonl').read_text('utf8').splitlines()]
truth=read(root/'scoring'/'targets.csv')
assert len(trials)==len(truth)==252
orders={}
for t,k in zip(trials,truth):
 assert t['trial_id']==k['trial_id']
 assert not any(w in t['prompt'] for w in ['huggingface','UR_','http:','https:','TWM','F:\\'])
 assert not any(w in t for w in ['target','answer','correct'])
 opt=json.loads(t['prompt'].split('\n\n')[-1])['candidates']
 order=''.join(a['id'] for a in opt);assert ''.join(sorted(order))=='ABCDEFGHIJKLMN'
 u=(t['repeat'],k['target'])
 assert orders.setdefault(u,order)==order
 assert len(t['images'])==dict(R1=13,R2=3,R3=15,R4=3,R5=18,L0=0)[t['representation']]
 assert all((pack/m).is_file() for m in t['images'])
assert len(orders)==42
print('validated',len(hashes),len(trials))
