"""Exact-match scoring for the frozen A–N pilot. Requires NumPy.
Pass --input responses.jsonl to reproduce the analysis from public data.
"""
from pathlib import Path
import argparse,csv,hashlib,json,itertools,collections
import numpy as np
IDS='ABCDEFGHIJKLMN'
VIEWS=('R1','R2','R3','R4','R5','L0')
KEYS={'status','ranked_candidate_ids','probabilities_percent','evidence'}
def read(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(path,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
        w.writeheader();w.writerows(rows)
def guard(pairs):
    d=dict(pairs)
    if len(d)!=len(pairs):raise ValueError('Duplicate JSON key')
    return d
def parse(obj):
    if obj.get('transport'):return 'transport',[],[]
    try:
        data=json.loads(obj['raw'],object_pairs_hook=guard)
        if not isinstance(data,dict) or set(data)!=KEYS:raise ValueError()
        rank=data['ranked_candidate_ids'];w=data['probabilities_percent'];e=data['evidence']
        if e is not None and not isinstance(e,str):raise ValueError()
        if data['status']=='unreadable' and rank==w==[] and e is None:return 'unreadable',[],[]
        if data['status']!='ok' or type(rank)!=list or len(rank)!=3 or len(set(rank))!=3:raise ValueError()
        if not all(isinstance(i,str) and len(i)==1 and i in IDS for i in rank):raise ValueError()
        if type(w)!=list or len(w)!=3 or any(type(a)!=int or a<0 or a>100 for a in w):raise ValueError()
        if sum(w)!=100 or w!=sorted(w,reverse=True):raise ValueError()
        if obj['representation']=='L0' and e is not None:raise ValueError()
        return 'ok',rank,w
    except (ValueError,TypeError,KeyError):return 'invalid',[],[]
def check_format():
    def response(a,b,st='ok'):
        return dict(representation='R2',raw=json.dumps(dict(status=st,ranked_candidate_ids=a,probabilities_percent=b,evidence=None)))
    assert parse(response(['F','A','B'],[50,50,0]))[0]=='ok'
    assert parse(response([],[],'unreadable'))[0]=='unreadable'
    for a,b in [('ABC',[60,30,10]),(list('AAA'),[40,40,20]),(list('ABX'),[80,10,10]),(list('ABC'),[60,20,10]),(list('ABC'),[99,True,0]),(list('ABC'),[80,9,11]),(list('ABC'),[50.,40,10]),(['','A','B'],[50,40,10])]:
        assert parse(response(a,b))[0]=='invalid'
    for s in ('','{}',None,'text',42,'{"a":1,"a":2}'):
        assert parse(dict(raw=s))[0]=='invalid'
    assert parse(dict(transport=True))[0]=='transport'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pct(n,d):return round(100*n/d,5)
def mean(vals):return round(float(np.mean(vals)),5) if vals else ''
def private(src,ids,d,cfg):
    missing=[uid for uid in ids if not (src/(uid+'.json')).is_file()]
    if missing:raise SystemExit(f'{len(missing)} missing trials. No partial score.')
    raw=[json.loads((src/(uid+'.json')).read_text('utf8')) for uid in ids]
    delivered=[o['thread_id'] for o in raw if not o['transport']]
    assert None not in delivered and len(delivered)==len(set(delivered))
    attempts=[]
    for obj in raw:
        logs=[json.loads((src/(obj['trial_id']+f'.attempt{i}.log')).read_text('utf8')) for i in range(1,obj['attempt']+1)]
        assert all(r['transport'] and r['raw'] is None for r in logs[:-1]) and logs[-1]==obj
        attempts+=logs
    threads=[o['thread_id'] for o in attempts if o['thread_id']]
    assert len(threads)==len(set(threads))
    assert not any(r['unexpected_tools'] for r in attempts)
    assert min(r['started'] for r in attempts)>cfg['utc']
    keys=('trial_id','repeat','representation','model','effort','cli','attempt','images','started','ended','exit_code','transport','unexpected_tools','raw')
    calls=[{k:o[k] for k in keys} for o in raw]
    for r,record in zip(calls,raw):
        for field in ('input_tokens','output_tokens'):
            r[field]=(record.get('usage') or {}).get(field)
    audit=dict(model=cfg['model'],cli=sorted(set(o['cli'] for o in calls)),effort=cfg['effort'],scheduled=len(ids),session_ids_verified=len(threads),distinct_delivered_sessions=len(delivered),attempts=len(attempts),transport_retries=len(attempts)-len(ids),unexpected_tools=0,first_start=min(r['started'] for r in attempts),last_end=max(r['ended'] for r in attempts),freeze_utc=cfg['utc'])
    (d/'audit.json').write_text(json.dumps(audit,indent=2)+'\n','utf8',newline='\n')
    (d/'responses.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in calls),'utf8',newline='\n')
    return calls
def main():
    check_format()
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    p.add_argument('--input',type=Path,help='Directory of runner JSONs or public responses.jsonl')
    p.add_argument('--out',type=Path)
    a=p.parse_args();root=a.root
    src=a.input or root/'responses';d=a.out or root/'results'
    d.mkdir(exist_ok=True,parents=True)
    cfg=json.loads((root/'protocol'/'freeze.json').read_text('utf8'))
    key=root/'scoring'/'targets.csv'
    assert sha(key)==cfg['hashes']['scoring/targets.csv']
    truth=read(key)
    ids=[r['trial_id'] for r in truth]
    assert len(set(ids))==len(ids)==252
    calls=private(src,ids,d,cfg) if src.is_dir() else [json.loads(s) for s in src.read_text('utf8').splitlines()]
    assert len(calls)==len(ids)
    data=[];seen=set()
    for keyrow,c in zip(truth,calls):
        assert all(str(c[k])==keyrow[k] for k in ('trial_id','repeat','representation'))
        assert c['model']==cfg['model'] and c['effort']==cfg['effort'] and not c['unexpected_tools']
        m=c['representation'];r=c['repeat'];o=keyrow['target']
        assert m in VIEWS and r in (1,2,3) and o in IDS and len(o)==1
        assert c['images']==dict(R1=13,R2=3,R3=15,R4=3,R5=18,L0=0)[m]
        seen.add((m,r,o))
        status,rank,weights=parse(c)
        data.append(dict(**keyrow,status=status,prediction=rank[0] if rank else '-',ranking=''.join(rank),**{f'weight{i+1}':weights[i] if rank else '' for i in range(3)},gap=weights[0]-weights[1] if rank else '',**{f'top{i}':int(o in rank[:i]) for i in [1,2,3]}))
    assert len(seen)==252
    save(d/'trials.csv',data)
    def subset(m,t=None,r=None):
        return [v for v in data if v['representation']==m and (not t or v['target']==t) and (not r or int(v['repeat'])==r)]
    def hits(group):return {f'top{k}':sum(v[f'top{k}'] for v in group) for k in (1,2,3)}
    summary=[];reps=[];cells=[];bias=[];matrices={}
    for m in VIEWS:
        group=subset(m);ok=[v for v in group if v['status']=='ok'];n=len(group)
        failures=collections.Counter(v['status'] for v in group)
        ranked=collections.Counter(v['prediction'] for v in ok)
        mat=[];unanimous=0
        for o in IDS:
            g=sorted(subset(m,o),key=lambda a:a['repeat'])
            counts=collections.Counter(v['prediction'] for v in g)
            unanimous+=int(len(counts)==1 and '-' not in counts)
            mat.append(dict(target=o,**{j:counts[j] for j in IDS},miss_invalid=counts['-']))
            cells.append(dict(representation=m,target=o,first_choices=''.join(v['prediction'] for v in g),**hits(g)))
            bias.append(dict(representation=m,candidate=o,chosen_first=ranked[o],chosen_any=sum(o in v['ranking'] for v in group),correct_first=counts[o]))
        save(d/'confusion'/(m+'.csv'),mat)
        matrices[m]=np.array([[r[o] for o in IDS] for r in mat])
        for rep in (1,2,3):reps.append(dict(representation=m,repeat=rep,n=14,**hits(subset(m,r=rep))))
        h=hits(group)
        summary.append(dict(representation=m,n=n,valid=len(ok),invalid=failures['invalid'],unreadable=failures['unreadable'],transport=failures['transport'],failure_pct=pct(n-len(ok),n),**h,**{k+'_pct':pct(v,n) for k,v in h.items()},unique_first=len(ranked),unanimous_objects=unanimous,objects_hit_at_least_once=sum(bool(row[row['target']]) for row in mat),**{k+'_mean':mean([v[k] for v in ok]) for k in ('weight1','weight2','weight3','gap')}))
    for name,g in [('summary',summary),('repeats',reps),('objects',cells),('choice_frequency',bias)]:
        save(d/(name+'.csv'),g)
    resources=[]
    for m in VIEWS:
        valid=[c for c in calls if c['representation']==m and c.get('input_tokens') is not None]
        if not valid:continue
        number=[int(c['input_tokens']) for c in valid]
        resources.append(dict(view=m,reported_calls=len(valid),attachments_per_call=valid[0]['images'],input_min=min(number),input_max=max(number),input_mean=mean(number),output_mean=mean([c['output_tokens'] for c in valid if c.get('output_tokens') is not None])))
    if resources:save(d/'usage.csv',resources)
    diffs=[]
    for m,b in itertools.permutations(VIEWS,2):
        for k in ('top1','top2','top3'):
            def arr(view):return np.array([r[k] for r in cells if r['representation']==view],dtype=int)
            delta=arr(m)-arr(b)
            loo=(delta.sum()-delta)/39*100
            diffs.append(dict(view=m,reference=b,endpoint=k,mean_difference_pp=round(float(delta.mean())*100/3,5),higher=int((delta>0).sum()),equal=int((delta==0).sum()),lower=int((delta<0).sum()),leave_one_out_min_pp=round(float(loo.min()),5),leave_one_out_max_pp=round(float(loo.max()),5)))
    save(d/'paired.csv',diffs)
    rng=np.random.default_rng(cfg['permutation_seed']);B=cfg['permutations']
    labels=np.stack([rng.permutation(14) for _ in range(B)])
    draws={m:matrices[m][np.arange(14)[None,:],labels].sum(axis=1) for m in VIEWS}
    null=[]
    for m in VIEWS:
        observed=int(matrices[m].trace());wins=int((draws[m]>=observed).sum())
        null.append(dict(view=m,observed_top1=observed,draws=B,seed=cfg['permutation_seed'],mean_null_hits=mean(draws[m].tolist()),at_least_observed=wins,upper_tail_mc=round((wins+1)/(B+1),7)))
    save(d/'permutation.csv',null)
    print('Validated',len(data),'answers. Top-k hit counts')
    for a in summary:print(a['representation'],a['top1'],a['top2'],a['top3'],'of',a['n'],'failures',a['n']-a['valid'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Use ordinary Python without -O')
    main()
