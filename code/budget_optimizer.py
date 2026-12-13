"""Conservative allocator: only settled outcomes and limit-passing cohorts qualify."""
def allocate(candidates,budget,objective,operator,limit):
    good=[]
    for c in candidates:
        n,d=c['outcomes'],c['denom']; sec=c['secondary']
        if n is None or n<=0 or sec is None: continue
        if not (sec<=limit if operator=='<=' else sec>=limit): continue
        if objective=='cost_per_outcome': score=c['spend']/n
        elif objective=='net_value':
            if c.get('value') is None: continue
            import math
            projected=math.floor(float(budget)*n/max(float(c['spend']),0.01))
            contribution=projected*(float(c['value'])-float(c.get('incentive') or 0))-float(budget)
            if contribution<=0: continue
            score=-contribution
        else: score=-n
        good.append((score,c))
    good.sort(key=lambda x:(x[0],x[1]['scope']['scope_id'],x[1]['ad']['ad_id']))
    if objective=='net_value': good=good[:1]
    remaining=float(budget); result=[]; used={}; scope_used={}
    for _,c in good:
        if remaining<=0: break
        key=(c['scope']['scope_id'],c['ad']['ad_id']); cap=remaining
        if c['scope'].get('max_spend_usd') is not None: cap=min(cap,float(c['scope']['max_spend_usd'])-scope_used.get(key[0],0))
        for l in c['limits']:
            if l.get('max_spend_usd') is not None: cap=min(cap,float(l['max_spend_usd'])-used.get(key,0))
        if cap<=0: continue
        result.append({'ad_variant_id':c['ad']['ad_id'],'scope':{'scope_id':key[0]},'allocation_usd':round(cap,2)})
        used[key]=used.get(key,0)+cap; scope_used[key[0]]=scope_used.get(key[0],0)+cap; remaining-=cap
    merged={}
    for x in result:
        k=(x['ad_variant_id'],x['scope']['scope_id']); merged[k]=merged.get(k,0)+x['allocation_usd']
    return [{'ad_variant_id':a,'scope':{'scope_id':s},'allocation_usd':round(v,2)} for (a,s),v in merged.items()]
