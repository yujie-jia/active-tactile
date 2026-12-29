"""Validate a downloaded anonymous bundle with the standard library only."""
import argparse,csv,json,hashlib
from pathlib import Path
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(root):
    pack=root/'agent'
    cfg=json.loads((root/'protocol'/'freeze.json').read_text('utf8'))
    for path in ('agent/trials.jsonl','agent/checksums.csv','protocol/prompts.json','protocol/vocabulary.csv','pipeline/run.py'):
        assert sha(root/path)==cfg['hashes'][path],path
    with (pack/'checksums.csv').open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    inventory=set()
    for row in rows:
        key=row['key']
        assert len(key)==20 and set(key)<=set('0123456789abcdef')
        rel='assets/'+key+'.jpg'
        assert sha(pack/rel)==row['sha256'],rel
        inventory.add(rel)
    assert len(rows)==len(inventory)==476
    counts={'R1':13,'R2':3,'R3':15,'R4':3,'R5':18,'L0':0}
    trials=[json.loads(line) for line in (pack/'trials.jsonl').read_text('utf8').splitlines()]
    assert len(set(t['trial_id'] for t in trials))==len(trials)==252
    used=set()
    for t in trials:
        assert set(t)=={'trial_id','representation','repeat','prompt','images'}
        assert t['repeat'] in (1,2,3)
        assert len(set(t['images']))==len(t['images'])==counts[t['representation']]
        envelope=json.loads(t['prompt'].split('\n\n')[-1])
        assert envelope['trial_id']==t['trial_id'] and envelope['representation']==t['representation']
        assert sorted(x['id'] for x in envelope['candidates'])==list('ABCDEFGHIJKLMN')
        assert 'target' not in envelope
        used.update(t['images'])
    assert inventory==used
    print('Validated 252 unique trials and 476 distinct image assets.')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run Python without -O.')
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    check(parser.parse_args().root)
