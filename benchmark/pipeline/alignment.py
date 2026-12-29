"""Post-run exact check of the label-permutation diagnostic on 14 fixed rows.
No model calls. Diagnostic only. Requires the CSV score outputs.
"""
from pathlib import Path
import argparse,math
import numpy as np
from score import VIEWS,IDS,read,save
def distribution(matrix):
    n=len(matrix);size=1<<n
    assert n<=14 and matrix.shape==(n,n)
    maximum=int(matrix.max(axis=1).sum())
    bins=np.zeros((size,maximum+1),dtype=np.int64)
    bins[0,0]=1
    for used in range(size-1):
        row=used.bit_count()
        available=(size-1)^used
        while available:
            bit=available&(-available)
            available^=bit
            gain=int(matrix[row,bit.bit_length()-1])
            bins[used|bit,gain:]+=bins[used,:maximum+1-gain]
    hist=bins[-1]
    assert int(hist.sum())==math.factorial(n)
    assert int(hist@np.arange(maximum+1))==int(matrix.sum())*math.factorial(n-1)
    return hist
def run(folder):
    assert distribution(np.eye(3,dtype=int)).tolist()==[2,3,0,1]
    summary={r['representation']:r for r in read(folder/'summary.csv')}
    records=[];rows=[]
    for v in VIEWS:
        confusion=read(folder/'confusion'/(v+'.csv'))
        assert ''.join(r['target'] for r in confusion)==IDS
        mat=np.asarray([[int(row[j]) for j in IDS] for row in confusion])
        assert mat.sum()==int(summary[v]['valid'])
        hist=distribution(mat);obs=int(mat.trace());n=int(hist.sum())
        assert obs==int(summary[v]['top1'])
        tail=int(hist[obs:].sum())
        records.append(dict(view=v,hits=obs,assignments=n,tail_incl_ties=tail,upper_fraction=round(tail/n,9)))
        rows.extend(dict(view=v,correct_first=k,assignments=int(value)) for k,value in enumerate(hist))
    save(folder/'alignment.csv',records)
    save(folder/'alignment_counts.csv',rows)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--results',type=Path,default=Path(__file__).resolve().parents[1]/'results')
    run(p.parse_args().results)
