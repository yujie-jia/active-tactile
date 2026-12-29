"""Freeze stimuli and trial schedule before acquiring responses."""
import random,hashlib,csv,json,sys,time,datetime
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[1]
protocol=root/'protocol'
pack=root/'agent'
score=root/'scoring'
for folder in [pack,score,protocol]:folder.mkdir(exist_ok=True)
seed=20261229
rng=random.Random(seed)
labels=[
('A',3,'Small light-blue 2-by-2 block','浅蓝色小块积木'),
('B',10,'Crispy snack sticks','脆脆条'),
('C',11,'Pocket tissues','纸巾'),
('D',2,'Large blue four-stud block','蓝色四角大积木'),
('E',6,'Mango milk lollipop','芒果牛奶棒棒糖'),
('F',8,'Wafer biscuits','威化饼干'),
('G',14,'Mixed nuts','坚果'),
('H',13,'Beef','牛肉'),
('I',9,'QQ gummy candy','QQ糖'),
('J',4,'Green 2-by-4 block','绿色两格积木'),
('K',7,'Imitation cake','仿制蛋糕'),
('L',5,'Purple 2-by-6 block','紫色三格积木'),
('M',15,'Black pen','黑笔'),
('N',12,'Braised egg','卤蛋')]
def write_csv(p,h,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f);w.writerow(h.split());w.writerows(rows)
def dump(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def nonce():return f'{rng.getrandbits(80):020x}'
template=(protocol/'original-v3.md').read_text(encoding='utf-8-sig').split('> You are participating')[1].split('\n')[0]
template='You are participating'+template
assert template.endswith('evidence.')
lang=template.split(' A robot')[0]+' No tactile observation is provided in this trial. Predict using only the candidate list and common task description. Select exactly'+template.split(' Select exactly')[1]
schema='Output keys only: "status" ("ok" or "unreadable"), "ranked_candidate_ids" (array of three distinct letters), "probabilities_percent" (array of three integers in descending or tied order), "evidence" (one short sentence or null). For unreadable input use empty arrays and null evidence. Use null evidence for a language-only trial.'
common='A rigid probe with a compliant tactile surface makes three vertical presses through foam, at the same placement. In each timed view, zero seconds is the start of the bottom hold. Read each sheet left-to-right, then top-to-bottom. Negative times are loading, then hold, then unloading. '
legends={
 'R1':common+'First image is the resting reference. Then four sheets per press show the internal tactile camera at 80 time samples. No external view.',
 'R2':'One map for each of three presses through foam. Each cell is the median vector during the bottom hold at a fixed marker. Cell values are magnitude, horizontal shift and vertical shift in px. Right and down are positive. Color scale 0 to 10 px.',
 'R3':common+'For each press, a signed time plot of the horizontal and vertical displacements (one row per marker, orange positive, blue negative, range +/-10 px) precedes four sheets of 6-by-4 marker fields. Each field cell lists magnitude, horizontal and vertical shifts in px. Positive is right and down. Magnitude scale 0 to 10 px.',
 'R4':common+'One plot per press. Top: baseline-corrected axial force (N) over time (s). Bottom: force vs. downward probe travel (mm, includes approach), then a close-up over time near hold. Blue is loading, brown hold, green unloading. This is system response including the foam, not intrinsic stiffness.',
 'L0':'No observations. Evidence must be null.'}
legends['R5']=legends['R3']+' After each press series there is a force plot. '+legends['R4'][len(common):]
write_csv(protocol/'vocabulary.csv','id en zh',[(a,en,zh) for a,num,en,zh in labels])
write_csv(score/'source_map.csv','answer source_group raw_name en zh',[(a,num,next((root/'samples').glob(f'{num:02}_*')).name[3:],en,zh) for a,num,en,zh in labels])
dump(protocol/'prompts.json',dict(instruction=template,language=lang,output=schema,legends=legends))
if (protocol/'freeze.json').exists():raise RuntimeError('Existing frozen release')
assets={};hashes=[];stimuli={}
for a,num,en,zh in labels:
    directory=next((root/'samples').glob(f'{num:02}_*'))
    assert (root/'qc'/f'{num:02}.sheets.ok').is_file()
    assert json.loads((directory/'00_协议与质检'/'审阅数据.js').read_text('utf8').split('=',1)[1][:-1])['force']
    for m,n in zip(['R1','R2','R3','R4','R5','L0'],[13,3,15,3,18,0]):
        files=[]
        for orig in sorted(directory.glob(m+'_*/AI_图片/*.png')):
            h=digest(orig)
            if h not in assets:
                key=nonce();dest=pack/'assets'/f'{key}.jpg'
                dest.parent.mkdir(exist_ok=True,parents=True)
                with Image.open(orig) as im:
                    im.thumbnail((1280,1280),Image.Resampling.LANCZOS)
                    im.convert('RGB').save(dest,format='JPEG',quality=90,subsampling=0)
                with Image.open(dest) as im:
                    assert not im.getexif()
                    hashes.append([key,digest(dest),im.width,im.height,h])
                assets[h]=dest.relative_to(pack).as_posix()
            files.append(assets[h])
        assert len(files)==n
        stimuli[a,m]=files
    assert set(stimuli[a,'R5'])==set(stimuli[a,'R3']+stimuli[a,'R4'])
    print('packaged',num,flush=True)
write_csv(pack/'checksums.csv','key sha256 width height input_png_sha256',hashes)
tasks=[];key=[]
for rep in [1,2,3]:
    block=[]
    for a,num,en,zh in labels:
        options=[dict(id=x,label=y) for x,_,y,z in labels]
        rng.shuffle(options)
        for m in ['R1','R2','R3','R4','R5','L0']:
            uid=nonce()
            envelope=dict(trial_id=uid,representation=m,candidates=options,legend=legends[m],request_evidence=m!='L0')
            msg='\n\n'.join([lang if m=='L0' else template,schema,json.dumps(envelope,ensure_ascii=False)])
            block.append((dict(trial_id=uid,representation=m,repeat=rep,prompt=msg,images=stimuli[a,m]),[uid,rep,m,a]))
    rng.shuffle(block)
    for item,k in block:tasks.append(item);key.append(k)
assert len(set(x[0] for x in key))==252
(pack/'trials.jsonl').write_text(''.join(json.dumps(x,ensure_ascii=False)+'\n' for x in tasks),encoding='utf8')
write_csv(score/'targets.csv','trial_id repeat representation target',key)
dump(protocol/'freeze.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),seed=seed,permutation_seed=81817,permutations=10000,model='gpt-6.3-astra',interface='codex exec --ephemeral',effort='low',temperature=None,token_limit=None,replicates=3,objects=14,primary='R3 top-1',schedules='Within object and repeat, identical candidate permutation across R1–R5 and language only. Randomized trial order per replicate.',intent_to_evaluate='Invalid or unreadable responses count as misses. No answer retries. At most two fresh retries for transport failures without any delivered prediction. Report failures.',transform='Pillow LANCZOS thumbnail within 1280x1280, no upsampling. JPEG quality 90, 4:4:4. No EXIF.',hashes={p.relative_to(root).as_posix():digest(p) for p in [pack/'trials.jsonl',pack/'checksums.csv',score/'targets.csv',protocol/'vocabulary.csv',protocol/'prompts.json',Path(__file__),root/'pipeline'/'run.py']}))

