"""Descriptive physical signal variation. No names are predicted here.
Use on the 15 unpacked sample folders. No raw camera collection is necessary.
"""
import argparse,json,csv,itertools
from pathlib import Path
import numpy as np
from score import IDS,save,read
def extract(root):
    labels={int(r['source_group']):r['answer'] for r in read(root/'scoring'/'source_map.csv')}
    labels[1]='control'
    by_id={}; stats=[]
    for p in sorted((root/'samples').iterdir()):
        uid=labels[int(p.name[:2])]
        src=(p/'00_协议与质检'/'审阅数据.js').read_text('utf-8-sig')
        records=json.loads(src.split('=',1)[1].strip()[:-1])['rows']
        streams={'hold_px':[],'motion_px':[],'force_N':[]}
        for r in records:
            f=np.array(r['f']); t=np.array(r['tm']);z=np.array(r['z'])
            x=np.array(r['delta']); ix=r['indices']
            s=np.array(r['ms']); h=r['hold']
            assert len(ix)==80 and len(h)>=25
            # Shared grid, actual nearest measurements, no interpolation or rescaling.
            centers=np.arange(-6500+84.375,7000,168.75)
            isensor=np.argmin(abs(t[:,None]-centers[None,:]),axis=0)
            assert np.array_equal(np.argmin(abs(s[:,None]-centers[None,:]),axis=0),ix)
            streams['hold_px'].append(np.median(x[h],axis=0))
            streams['motion_px'].append(x[ix])
            streams['force_N'].append(f[isensor])
            stats.append(dict(id=uid,press=r['n'],camera_frames=len(x),force_readings=len(f),hold_frames=len(h),contact_window_frames=r['off']-r['on'],samples_inside=sum(int(r['on']<=q<r['off']) for q in ix),hold_samples=sum(int(q in h) for q in ix),onset_s=round(s[r['on']]/1000,4),release_s=round(s[r['off']]/1000,4),max_shift_px=round(float(np.linalg.norm(x,axis=-1).max()),5),peak_N=round(float(f.max()),5),travel_mm=round(float(z.max()),5)))
        by_id[uid]=streams
    assert len(by_id)==15
    return by_id,stats
def distance(a,b,channel):
    diff=np.asarray(a)-np.asarray(b)
    sq=np.square(diff)
    if channel!='force_N':sq=sq.sum(axis=-1)
    return float(np.sqrt(sq.mean()))
def main(root,out):
    data,stats=extract(root)
    save(out/'signal_summary.csv',stats)
    rows=[];summary=[]
    for k in data['A']:
        within=[];between=[]
        for o in IDS:
            g=data[o][k]
            w=[distance(g[a],g[b],k) for a,b in itertools.combinations(range(3),2)]
            b=[distance(g[j],data[q][k][j],k) for q in IDS if q!=o for j in range(3)]
            within.append(np.median(w));between.append(np.median(b))
            rows.append(dict(id=o,signal=k,within_median=round(within[-1],6),between_median=round(between[-1],6)))
        rec=dict(signal=k,median_within=round(np.median(within),6),median_between=round(np.median(between),6),within_lt_between=sum(int(x<y) for x,y in zip(within,between)))
        summary.append(rec);print(rec)
    save(out/'variation.csv',rows)
    save(out/'variation_summary.csv',summary)
    for field in stats[0]:
        if field in ('id','press'):continue
        values=[r[field] for r in stats if r['id']!='control']
        print(field,min(values),max(values),round(float(np.median(values)),4),round(float(sum(values)),3))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--out',type=Path)
    a=p.parse_args();main(a.root,a.out or a.root/'results')
