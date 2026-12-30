"""Local audit. Read the frozen stimuli and logs without writing into their directories.
Run from TWM/diagnostics alongside the original distribution. Python 3.12, NumPy, Pillow.
"""
from pathlib import Path
import csv,hashlib,json,re,math,statistics,itertools,collections,sys
from PIL import Image
from zipfile import ZipFile
import numpy as np
d=Path(__file__).resolve().parent
v=d.parent
ids='ABCDEFGHIJKLMN'
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def lines(p):return [json.loads(s) for s in p.read_text('utf8').splitlines()]
def save(name,l):
    with (d/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=l[0]);w.writeheader();w.writerows(l)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def num(x):return round(float(x),5)
def get(r):return json.loads((r/'00_协议与质检/审阅数据.js').read_text('utf8').split('=',1)[1].strip()[:-1])['rows']
def corr(x,y):return np.corrcoef(x.ravel(),y.ravel())[0,1]
def cos(x,y):return x.ravel()@y.ravel()/np.linalg.norm(x)/np.linalg.norm(y)
def read_peak(img):
    # Force in N. Use only the top plot and the public, shared coordinates and palette.
    rgb=np.asarray(img,dtype=float)
    assert rgb.shape==(960,1280,3)
    # Find colored loading/hold/unloading pixels, avoiding axis labels and border.
    view=rgb[139:410,82:1223,:]
    y,x=np.where((np.ptp(view,axis=2)>72)&(view.min(axis=2)<107))
    return 22-((y.min()+139+.5)*1760/1280-190)*24/376
def r2_from_colors(img):
    # Sample the blank part of each cell, avoiding text and arrows.
    rgb=np.asarray(img,dtype=float)
    assert rgb.shape==(800,640,3)
    ramp=np.array([(247,250,252),(208,235,231),(133,205,199),(65,160,177),(44,102,148),(34,54,111),(34,27,79)])
    lut=np.array([np.interp(np.linspace(0,6,1001),np.arange(7),x) for x in ramp.T]).T
    vals=[]
    for i in range(6):
        for j in range(4):
            y,x=178+80*i,68+132*j
            sample=np.median(rgb[y+5:y+13,x+6:x+19,:],axis=(0,1))
            vals.append(np.argmin(((lut-sample)**2).sum(1))/100)
    return np.array(vals)
def hold(r):return np.median(np.asarray(r['delta'])[r['hold']],axis=0)
def audit():
    ps=json.loads((v/'protocol/prompts.json').read_text('utf8'))
    cfg=json.loads((v/'protocol/freeze.json').read_text('utf8'))
    assert all(sha(v/k)==h for k,h in cfg['hashes'].items())
    objs={x['answer']:int(x['source_group']) for x in read(v/'scoring/source_map.csv')}
    rows={k:get(next((v/'samples').glob(f'{z:02d}_*'))) for k,z in dict(objs,control=1).items()}
    vocab={x['id']:x['en'] for x in read(v/'protocol/vocabulary.csv')}
    checks={r['key']:r for r in read(v/'agent/checksums.csv')}
    T={t['trial_id']:t for t in lines(v/'agent/trials.jsonl')}
    R={r['trial_id']:r for r in lines(v/'results/responses.jsonl')}
    S={r['trial_id']:r for r in read(v/'results/trials.csv')}
    assert len(R)==len(T)==len(S)==252 and T.keys()==R.keys()==S.keys()
    if len(sys.argv)>1:
        path=Path(sys.argv[1]); assert sha(path)==next(r['sha256'] for r in read(v/'protocol/archives.csv') if r['path']=='agent-inputs.zip')
        with ZipFile(path) as z:
            assert z.testzip() is None
            assert all(z.read(n)==(v/n).read_bytes() for n in z.namelist() if not n.endswith('/'))
    files={};orders={};sessions=set();ev=[];total=0
    for c,r in checks.items():
        p=v/'agent/assets'/(c+'.jpg')
        with Image.open(p) as im:
            im.load()
            assert im.mode=='RGB' and im.size==(int(r['width']),int(r['height'])) and not im.getexif()
        assert sha(p)==r['sha256'];total+=1
    assert total==476
    for uid,t in T.items():
        mode=t['representation'];x=S[uid];o=x['target'];rep=t['repeat']
        chunks=t['prompt'].split('\n\n');a=json.loads(chunks[-1]);prompt=ps['language' if mode=='L0' else 'instruction']
        assert len(chunks)==3 and chunks[:2]==[prompt,ps['output']] and a['legend']==ps['legends'][mode]
        assert a['request_evidence']==(mode!='L0') and a['representation']==mode
        assert {c['id']:c['label'] for c in a['candidates']}==vocab and len(a['candidates'])==14
        assert files.setdefault((o,mode),t['images'])==t['images']
        order=''.join(c['id'] for c in a['candidates'])
        assert orders.setdefault((o,rep),order)==order
        if (v/'responses').exists():
            log=json.loads((v/'responses'/(uid+'.json')).read_text('utf8'))
            assert log['exit_code']==0 and not log['unexpected_tools'] and not log['errors'] and log['raw']==R[uid]['raw']
            assert log['images']==len(t['images'])==R[uid]['images'] and log['thread_id'] not in sessions
            sessions.add(log['thread_id'])
        try:obs=json.loads(R[uid]['raw'])['evidence'] or ''
        except json.JSONDecodeError:
            assert x['status']=='invalid';obs=''
        m=re.search(r'(\d+(?:\.\d+)?)\s*N\b',obs)
        val=float(m[1]) if m else None
        peakmed=float(np.median([np.max(r['f']) for r in rows[o]]))
        ev.append(dict(trial=uid,view=mode,object=o,block=rep,status=x['status'],top1=x['prediction'],ranking=x['ranking'],hit=x['top1'],listed_at=order.index(x['prediction'])+1 if x['ranking'] else '',input_tokens=R[uid]['input_tokens'],n_images=len(t['images']),N_reported=val if m else '',median_peak_N=num(peakmed) if m else '',abs_difference_N=num(abs(val-peakmed)) if m else '',evidence=obs))
    save('evidence.csv',ev)
    def packet(o,m,n):return Image.open(v/'agent'/files[o,m][n])
    print('Original tasks, fixed prompt and file audit',len(T),total,len(sessions),len(orders),sum(len(t['images']) for t in T.values()))
    allpress=[];shifts=[];jumps=[];errors=[];holdsh=[];maxima=[];cosines=[];cross=[];targets=[]
    for o in ids:
        assert files[o,'R5']==sum([files[o,'R3'][i*5:i*5+5]+[files[o,'R4'][i]] for i in range(3)],[])
        for j,r in enumerate(rows[o]):
            c=rows['control'][j]
            hd=hold(r);cd=hold(c)
            y=np.array(r['delta']); xy=y[r['indices']];mags=np.linalg.norm(xy,axis=2)
            sel=np.array(r['indices']);on=(sel>=r['on'])&(sel<r['off'])
            both=on[1:]&on[:-1]
            pos=mags[on]*220/640
            jumps.extend(np.linalg.norm(np.diff(xy,axis=0)[both],axis=2).ravel()*220/640)
            shifts.extend(pos.ravel());holdsh.extend(np.linalg.norm(hd,axis=1)*220/640)
            cosines.append(cos(hd,cd))
            with packet(o,'R2',j) as pic:color=r2_from_colors(pic)
            with packet(o,'R4',j) as pic:npeak=read_peak(pic)
            errors.extend(np.abs(color-np.linalg.norm(hd,axis=1)))
            maxima.append(abs(npeak-max(r['f'])))
            center=[5,6,9,10,13,14,17,18];edge=[k for k in range(24) if k not in center]
            mag=np.linalg.norm(hd,axis=1)
            ctr=np.linalg.norm(cd,axis=1)
            reading=round(float(mags[40,23]),2)
            targets.append(dict(object=o,press=j+1,peak_N=num(max(r['f'])),cell_px=reading,stamp_ms=num(r['ms'][sel[40]])))
            allpress.append(dict(object=o,press=j+1,active_sheet_frames=int(on.sum()),hold_sheet_frames=sum(int(k in r['hold']) for k in sel),peak_N=num(max(r['f'])),jpeg_peak_N=num(npeak),ctrl_peak_N=num(max(c['f'])),peak_diff_N=num(max(r['f'])-max(c['f'])),hold_median_projected_px=num(np.median(mag)*220/640),hold_max_projected_px=num(np.max(mag)*220/640),sheet_active_median_projected_px=num(np.median(pos)),hold_edge_mean_px=num(mag[edge].mean()),hold_inner_mean_px=num(mag[center].mean()),ctrl_edge_mean_px=num(ctr[edge].mean()),ctrl_inner_mean_px=num(ctr[center].mean()),hold_cosine_to_ctrl=num(cosines[-1]),R2_color_mae_px=num(abs(color-mag).mean()),R3_cell=reading))
    save('display.csv',allpress);save('readout-key.csv',targets)
    print('edge>center',sum(x['hold_edge_mean_px']>x['hold_inner_mean_px'] for x in allpress),sum(x['ctrl_edge_mean_px']>x['ctrl_inner_mean_px'] for x in allpress))
    for k,x in [('active projected',shifts),('adjacent projected',jumps),('hold projected',holdsh),('R2 color error',errors),('R4 peak error',maxima),('hold cosine with foam',cosines)]:
        print(k,len(x),'min,med,p95,max',np.round(np.percentile(x,[0,50,95,100]),4),'mean',num(np.mean(x)),'<1',num(np.mean(np.asarray(x)<1)))
    print('Hold field vs foam >=0.9 cosine',sum(c>=.90 for c in cosines),'1px total',sum(a<1 for a in shifts),'adjacent',sum(a<1 for a in jumps))
    agg=[]
    for m in ['R1','R2','R3','R4','R5','L0']:
        l=[r for r in ev if r['view']==m and r['status']=='ok']
        first=collections.Counter(x['top1'] for x in l)
        subsets=collections.Counter(''.join(sorted(x['ranking'])) for x in l)
        theme={'R1':'round','R2':'outward','R3':'outward','R4':'hysteresis','R5':'outward','L0':'^$'}[m]
        modes=first.most_common(1)[0];triple=subsets.most_common(1)[0]
        mentioned=[x for x in l if x['N_reported']!='']
        rec=dict(view=m,valid=len(l),mode=modes[0],mode_n=modes[1],unique_top1=len(first),most_frequent_set=triple[0],set_count=triple[1],mentions=theme,mentions_n=sum(bool(re.search(theme,x['evidence'],re.I)) for x in l),N_mentions=len(mentioned),N_within_05=sum(x['abs_difference_N']<=.50 for x in mentioned),N_correct=sum(int(x['hit']) for x in mentioned),top1_given_first=sum(x['listed_at']==1 for x in l))
        print(rec);agg.append(rec)
    save('patterns.csv',agg)
    print('R5 all valid C+K',sum(set('CK')<=set(x['ranking']) for x in ev if x['view']=='R5'))
if __name__=='__main__':audit()
