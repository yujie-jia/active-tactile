"""Freeze the separate 28-call exploratory readout diagnostic. Never change the primary data."""
from pathlib import Path
import csv,json,random,hashlib,datetime
d=Path(__file__).resolve().parent
v=d.parent
def read(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
def build():
    a=d/'agent';q=d/'protocol'
    a.mkdir(exist_ok=True);q.mkdir(exist_ok=True)
    assert not (q/'freeze.json').exists() and not (d/'private').exists()
    root=json.loads((v/'protocol/freeze.json').read_text('utf8'))
    for k,h in root['hashes'].items():assert sha(v/k)==h,k
    labels='ABCDEFGHIJKLMN'
    keys={r['trial_id']:r['target'] for r in read(v/'scoring/targets.csv')}
    original=[t for t in map(json.loads,(v/'agent/trials.jsonl').read_text('utf8').splitlines()) if t['repeat']==1 and t['representation']=='R5']
    assert len(original)==14
    # Only per-candidate letters vary within each pair. No trial ID is shown to the model.
    prompt="""Identify one hidden object from the 14 names below. The robot makes three consecutive vertical presses through foam at the same placement. The internal camera tracks 24 markers on the sensor. Neither the camera nor the displacement maps show the object's outline directly. The force is the response of the foam, probe, support and object together. A common outward field or a smooth force loop alone is not diagnostic of the object's identity. Use only these images and the names, without tools, examples or previous trials.

There are 18 images in three identical groups of six. Each press has one signed displacement timeline (x right, y down, positive orange and negative blue, +/-10 px), four field sheets in time order (left to right, then down), then a force plot. Zero seconds is bottom arrival. The three entries of a field cell are magnitude, dx and dy in px, top to bottom. The force plot shows force over time at the top, force vs downward travel and a hold inset below. Travel includes the approach. The inset is cropped to 10-20 N. Blue, brown and green mark loading, hold and unloading.

First report two measurements for each of the three presses in order:
- peak_N: estimate the maximum axial force in newtons from each TOP force-time plot (images 6, 12 and 18). Use the full plot, not the inset.
- cell_px: on each field sheet labeled 3 of 4 (images 4, 10 and 16), use the UPPER LEFT small map (about +0.33 s). Copy the bold magnitude in its BOTTOM RIGHT cell, row 6, column C4. Use the first of the three numbers in that cell.
Use null for any individual measurement you cannot read. Then choose the single most likely object from the supplied list, considering all the observations including spatial asymmetry, contact duration and changes across the three presses. Use the letter assigned in this list. Make a best choice even if uncertain. Return only a JSON object with keys in this order: "peak_N" (array of three numbers or nulls), "cell_px" (array of three numbers or nulls), "choice" (one letter), "evidence" (one brief sentence describing an observable feature).

Candidates:
"""
    seed=20261230; rng=random.Random(seed)
    tasks=[];targets=[]
    for x in original:
        old=x['trial_id']; candidates=json.loads(x['prompt'].split('\n\n')[-1])['candidates']
        y=list(labels)
        while any(l==r for l,r in zip(labels,y)):rng.shuffle(y)
        for case,m in [('fixed',labels),('remap',''.join(y))]:
            mapping=dict(zip(labels,m)); block=[{'id':mapping[c['id']],'label':c['label']} for c in candidates]
            taskid=f'{rng.getrandbits(80):020x}'
            tasks.append(dict(trial_id=taskid,representation=case,repeat=1,prompt=prompt+json.dumps(block),images=['../../agent/'+path for path in x['images']]))
            targets.append(dict(trial_id=taskid,condition=case,source_trial=old,target=keys[old],shown_ids_in_original_A_to_N_order=m))
        assert tasks[-1]['images']==tasks[-2]['images'] and len(tasks[-1]['images'])==18
    rng.shuffle(tasks)
    (a/'trials.jsonl').write_text(''.join(json.dumps(t)+'\n' for t in tasks),encoding='utf8')
    (a/'checksums.csv').write_bytes((v/'agent/checksums.csv').read_bytes())
    sums={r['key']:r['sha256'] for r in read(a/'checksums.csv')}
    for t in tasks:
        for path in t['images']:assert sha(a/path)==sums[Path(path).stem]
    write(d/'keys.json',targets)
    (d/'prompt.txt').write_text(prompt+'<same ordered names as the corresponding first-block R5 task, with fixed or deranged letters>',encoding='utf8')
    script=(v/'pipeline/run.py').read_text('utf8').replace('range(1,4)','range(1,2)').replace('if not transport or seq==3:', 'if True:').replace("default=252","default=28").replace("'responses')","'private')").replace("default=Path(__file__).resolve().parents[1]/'agent'","default=Path(__file__).resolve().parent/'agent'").replace("default=Path(__file__).resolve().parents[1]/'private'","default=Path(__file__).resolve().parent/'private'")
    assert 'range(1,2)' in script and 'range(1,4)' not in script
    (d/'diagnostic_runner.py').write_text(script,encoding='utf8')
    write(q/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),seed=seed,model=root['model'],effort=root['effort'],purpose='Exploratory post hoc check. No changes to the official scores.',plan='28 fresh sessions. Original R5 block 1 images and list order. Identical measurement-first prompt and one choice. Derange all 14 IDs in one of each pair. No retries. Report top1 after reversing ID mapping, agreement by letter and by name, peak errors <=0.50 N and cell errors <=0.10 px (rounded display). Record missing as failures and conditional MAE separately. Compare to original R5 block 1 descriptively. Readings correlated across runs and presses.',hashes={p.relative_to(d).as_posix():sha(p) for p in [a/'trials.jsonl',a/'checksums.csv',d/'keys.json',d/'prompt.txt',d/'diagnostic_runner.py']}))
    print('Diagnostic frozen',len(tasks),sha(q/'freeze.json'))
if __name__=='__main__':build()

