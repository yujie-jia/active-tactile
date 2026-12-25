"""Time-binned display smoothing. Never changes recorded samples."""
import numpy as np


def display_series(t, data, mode):
    if mode==0 or len(t)<3:
        return t,data
    # Bin first so that jitter and irregular spacing don't skew kernel width.
    span = t[-1]-t[0]
    n = max(1,min(240,int(span/(0,.025,.06)[mode])))
    bins = np.minimum(n-1,np.floor((t-t[0])*n/max(span,1e-9)).astype(int))
    keys, starts, counts = np.unique(bins,return_index=True,return_counts=True)
    times = np.add.reduceat(t,starts)/counts
    means = np.add.reduceat(data,starts,axis=0)/counts[:,None]
    out = means.copy()
    for block in np.split(np.arange(len(keys)),np.flatnonzero(np.diff(keys)>1)+1):
        values = means[block]
        pad = np.pad(values,((2,2),(0,0)),mode="edge")
        out[block] = sum(w*pad[i:i+len(values)] for i,w in enumerate([1,4,6,4,1]))/16
    return times,out
