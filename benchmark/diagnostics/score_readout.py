"""Score 28 post hoc calls only. No model calls. Run in the diagnostic directory."""
from pathlib import Path
import json,csv,sys,collections,hashlib,statistics,math
d=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_text('utf8'))
def rd(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def dump(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
def save(p,l):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=l[0]);w.writeheader();w.writerows(l)
labels='ABCDEFGHIJKLMN'
keys={x['trial_id']:x for x in load(d/'keys.json')}
assert len(keys)==28
cfg=load(d/'protocol/freeze.json')
if '--extract' in sys.argv:
    for name,h in cfg['hashes'].items():assert hashlib.sha256((d/name).read_bytes()).hexdigest()==h
    assert len(list((d/'private').glob('*.json')))==28
    orig={load(p)['thread_id'] for p in (d.parent/'responses').glob('*.json')}
    seen=set();replies=[]
    assert len(orig)==252
    tasks=[json.loads(line) for line in (d/'agent/trials.jsonl').read_text('utf8').splitlines()]
    assert len(tasks)==28
    for t in tasks:
        r=load(d/'private'/(t['trial_id']+'.json'))
        assert r['thread_id'] and r['thread_id'] not in seen|orig and not r['unexpected_tools'] and r['attempt']==1
        assert not r['transport'] and r['exit_code']==0 and r['trial_id']==t['trial_id'] and r['representation']==t['representation']
        assert len(t['images'])==r['images']==18 and r['started']>cfg['utc']
        seen.add(r['thread_id'])
        x={k:r[k] for k in ['trial_id','model','effort','cli','attempt','started','ended','images','raw']}
        x.update({k:r['usage'][k] for k in ['input_tokens','output_tokens']})
        replies.append(x)
    assert len(seen)==28
    (d/'readout.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in replies),encoding='utf8')
    (d/'original-block1.csv').write_bytes((d.parent/'results/trials.csv').read_bytes())
    save(d/'original-block1.csv',[x for x in rd(d/'original-block1.csv') if x['repeat']=='1' and x['representation']=='R5'])
    dump(d/'session-checks.json',dict(sessions=len(seen),checked_against_original=len(orig),shared_session_ids=len(seen&orig),tool_calls=0,extra_attempts=0,first_start=min(r['started'] for r in replies),last_end=max(r['ended'] for r in replies)))
replies={r['trial_id']:r for r in map(json.loads,(d/'readout.jsonl').read_text('utf8').splitlines())}
assert set(keys)==set(replies)
truth={(x['object'],int(x['press'])):x for x in rd(d/'readout-key.csv')}
base={r['trial_id']:r for r in rd(d/'original-block1.csv')}
assert len(truth)==42 and len(base)==14
out=[];measure=[]
for uid,key in keys.items():
    cond=key['condition'];o=key['target'];lex=key['shown_ids_in_original_A_to_N_order']
    assert sorted(lex)==list(labels) and (lex==labels if cond=='fixed' else all(a!=b for a,b in zip(labels,lex)))
    old=base[key['source_trial']];assert old['target']==o
    try:pred=json.loads(replies[uid]['raw'])
    except ValueError:pred={}
    letter=pred.get('choice')
    candidate=labels[lex.index(letter)] if letter in list(labels) else '-'
    row=dict(trial_id=uid,condition=cond,object=o,target_shown=lex[labels.index(o)],answer_shown=letter,answer_decoded=candidate,hit=int(o==candidate),original_top1=old['prediction'],original_hit=old['top1'])
    for k,tol in [('peak_N',.5),('cell_px',.1)]:
        a=pred.get(k,[])
        if not isinstance(a,list) or len(a)!=3:a=[None]*3
        ok=0
        for j,x in enumerate(a,1):
            actual=float(truth[o,j][k])
            error=round(abs(actual-x),6) if type(x) in (int,float) and math.isfinite(x) else None
            passed=int(error!=None and error<=tol)
            measure.append(dict(trial_id=uid,condition=cond,object=o,press=j,measure=k,expected=actual,response=x,abs_error=error,within=passed))
            ok+=passed
        row[k+'_pass']=ok
    row.update(evidence=pred.get('evidence'))
    out.append(row)
save(d/'measurements.csv',measure);save(d/'identification.csv',out)
result={}
for cond in ['fixed','remap','both']:
    cur=[r for r in out if r['condition']==cond or cond=='both']
    valid=[r for r in cur if r['answer_decoded']!='-']
    perfect=[r for r in cur if r['peak_N_pass']==r['cell_px_pass']==3]
    stats=dict(n=len(cur),valid=len(valid),hits=sum(r['hit'] for r in cur),all_six=len(perfect),hits_given_all_six=sum(r['hit'] for r in perfect),decoded=dict(collections.Counter(r['answer_decoded'] for r in cur)),shown=dict(collections.Counter(r['answer_shown'] for r in cur)),same_as_original=sum(r['answer_decoded']==r['original_top1'] for r in cur))
    for k in ('peak_N','cell_px'):
        s=[r for r in measure if r['measure']==k and (cond=='both' or r['condition']==cond)]
        errs=[r['abs_error'] for r in s if r['abs_error']!=None]
        stats[k]=dict(n=len(s),read=len(errs),within=sum(r['within'] for r in s),mae=round(statistics.mean(errs),5) if errs else None,median=round(statistics.median(errs),5) if errs else None,exact=sum(e==0 for e in errs))
    result[cond]=stats
pairs=[(a,b) for a in out if a['condition']=='fixed' for b in out if b['condition']=='remap' and a['object']==b['object'] and '-' not in (a['answer_decoded'],b['answer_decoded'])]
result['pairs']=dict(valid=len(pairs),same_letter=sum(a['answer_shown']==b['answer_shown'] for a,b in pairs),same_name=sum(a['answer_decoded']==b['answer_decoded'] for a,b in pairs),original_block1_hits=sum(int(x['top1']) for x in base.values()))
dump(d/'summary.json',result)
print(json.dumps(result,ensure_ascii=False))

