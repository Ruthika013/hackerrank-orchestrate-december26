def latest(records, cutoff, keys):
    out={}
    for r in records:
        if r['reported_on']>cutoff: continue
        k=tuple(r[x] for x in keys)
        if k not in out or r['reported_on']>out[k]['reported_on']: out[k]=r
    return list(out.values())
def pct(n,d): return None if n is None or not d else 100*n/d
