"""Generate official output.csv from supplied December challenge records."""
import argparse,csv,re
from pathlib import Path
from data_loader import ROOT,DATA,Store,read_csv,compact
from performance_analysis import latest,pct
from budget_optimizer import allocate
HEADER=['case_id','allocations_json','unallocated_budget_usd','decision_metrics_json','creative_recommendations_json','comparisons_json','evidence_refs_json','rationale']
def plan(req,store):
    cid,cutoff=req['case_id'],req['as_of']; scopes=store.q('case_scopes','SELECT * FROM case_scopes WHERE case_id=? AND eligible=1',(cid,))
    ads={x['ad_id']:x for x in store.q('ads',"SELECT * FROM ads WHERE campaign_id=? AND ad_source='campaign'",(req['campaign_id'],))}
    ds=[]
    for s in scopes: ds+=store.q('delivery_report','SELECT * FROM delivery_report WHERE scope_id=? AND delivery_date<=?',(s['scope_id'],cutoff))
    ids={d['delivery_id'] for d in ds}
    outcomes=latest(store.q('outcome_reports','SELECT * FROM outcome_reports WHERE reported_on<=?',(cutoff,)),cutoff,['delivery_id','event'])
    seconds=latest(store.q('secondary_reports','SELECT * FROM secondary_reports WHERE reported_on<=?',(cutoff,)),cutoff,['delivery_id','metric'])
    values={}
    if req.get('outcome_value_usd'): values['*']=float(req['outcome_value_usd'])
    m=re.search(r'\$(\d+(?:\.\d+)?) per qualifying unit for (ad_[\w-]+) and \$(\d+(?:\.\d+)?) for (ad_[\w-]+)',req['question'])
    if m: values[m.group(2)]=float(m.group(1)); values[m.group(4)]=float(m.group(3))
    cand=[]; metrics=[]; refs=[]; summary={}
    for d in ds:
        ad=ads.get(d['ad_id'])
        if not ad: continue
        s=next(x for x in scopes if x['scope_id']==d['scope_id'])
        o=next((x for x in outcomes if x['delivery_id']==d['delivery_id'] and x['event']==req['success_event']),None)
        z=next((x for x in seconds if x['delivery_id']==d['delivery_id'] and x['metric']==req['secondary_metric']),None)
        op=bool(o and o.get('settles_on') and o['settles_on']>cutoff); sp=bool(z and z.get('settles_on') and z['settles_on']>cutoff)
        n=o['count'] if o and not op else None; val=pct(z['numerator'],z['denominator']) if z and not sp else None
        lim=float(req['secondary_limit_pct']); passed=None if val is None else (val<=lim if req['secondary_operator']=='<=' else val>=lim)
        limits=store.q('ad_limits','SELECT * FROM ad_limits WHERE scope_id=? AND ad_id=? AND effective_on<=? AND reported_on<=? ORDER BY reported_on DESC',(s['scope_id'],ad['ad_id'],cutoff,cutoff))[:1]
        cand.append({'scope':s,'ad':ad,'outcomes':n,'denom':z['denominator'] if z else None,'secondary':val,'spend':d['spend_usd'],'value':values.get(ad['ad_id'],values.get('*')),'incentive':req.get('incentive_cost_usd'),'limits':limits})
        primary=n if req['objective']=='max_confirmed_outcomes' else (d['spend_usd']/n if n else None)
        metrics.append({'ad_variant_id':ad['ad_id'],'scope':{'scope_id':s['scope_id']},'primary':{'name':req['objective'],'value':primary,'unit':'outcomes' if req['objective']=='max_confirmed_outcomes' else 'USD','status':'confirmed' if n is not None else ('pending' if op else 'unavailable')},'secondary':{'name':req['secondary_metric'],'value':val,'unit':'percent','status':'confirmed' if val is not None else ('pending' if sp else 'unavailable'),'operator':req['secondary_operator'],'limit':lim,'meets_limit':passed}})
        summary[d['delivery_id']]={'n':n,'spend':d['spend_usd'],'sec':val,'sn':z['numerator'] if z else None,'sd':z['denominator'] if z else None}
        for r in (o,z):
            if r: refs.append({'source_id':r['report_id'],'detail':f"{ad['ad_id']} cohort report for {d['delivery_id']}"})
        refs.append({'source_id':d['delivery_id'],'detail':f"{d['delivery_date']} delivery; ${d['spend_usd']:.2f} spend"})
    alloc=allocate(cand,float(req['budget_usd']),req['objective'],req['secondary_operator'],float(req['secondary_limit_pct']))
    spent=sum(x['allocation_usd'] for x in alloc); left=round(float(req['budget_usd'])-spent,2)
    # Completed test designs are reported only when both assigned arms are in eligible case deliveries.
    tests=store.q('ab_tests','SELECT * FROM ab_tests WHERE reported_on<=? ORDER BY comparison_id,arm_id',(cutoff,)); groups={}
    for t in tests:
        if t['delivery_id'] in ids: groups.setdefault(t['comparison_id'],[]).append(t)
    comps=[]
    for tid,arms in groups.items():
        if len({a['arm_id'] for a in arms})<2: continue
        result=[]
        for a in arms:
            q=summary.get(a['delivery_id'],{}); result.append(f"{a['arm_id']} spend ${q.get('spend',0):.2f}, outcomes {q.get('n')}, secondary {q.get('sec')}% (n={q.get('sn')}, denominator={q.get('sd')})")
        comps.append({'status':'analyzed','comparison_id':tid,'arms':[a['arm_id'] for a in arms],'varied':list(dict.fromkeys(a['changed_element'][:100] for a in arms))[:2],'held_fixed':list(dict.fromkeys(a['held_fixed'][:100] for a in arms))[:2],'finding':'Settled eligible arm records: '+'; '.join(result)})
        refs.append({'source_id':tid,'detail':'completed comparison design and arm assignment'})
    comps=comps[:1]
    creative=[]
    if any(x in req['question'].lower() for x in ('video','opening','creative','test')):
        segments=[]
        for d in ds: segments+=store.q('video_segment_metrics','SELECT * FROM video_segment_metrics WHERE delivery_id=? AND reported_on<=?',(d['delivery_id'],cutoff))
        if segments:
            seg=max(segments,key=lambda x:(x['cta_clicks'] or 0)/max(x['playbacks_at_start'],1)); start=seg['segment_start_ms']//1000; end=seg['segment_end_ms']//1000
            ref=f"{start//60:02}:{start%60:02}–{end//60:02}:{end%60:02}"
            dr=next(d for d in ds if d['delivery_id']==seg['delivery_id'])
            creative=[{'ad_variant_id':dr['ad_id'],'element':'video segment','reference':ref,'proposed_change':'Test this observed segment as the opening while holding audience, placement, offer, and remaining creative fixed.'}]
            refs.append({'source_id':seg['segment_report_id'],'detail':f"segment {ref}; {seg['cta_clicks']} CTA clicks from {seg['playbacks_at_start']} starts"})
    mm={}
    for x in metrics:mm[(x['ad_variant_id'],x['scope']['scope_id'])]=x
    rr={}
    for x in refs:rr[x['source_id']]=x
    refs=list(rr.values())[:10]
    rationale=f"${spent:.2f} allocated to eligible placements with settled outcomes and secondary evidence within the stated limit; ${left:.2f} remains unallocated where evidence or caps do not support more spend."
    return {'case_id':cid,'allocations_json':compact(alloc),'unallocated_budget_usd':left,'decision_metrics_json':compact(list(mm.values())),'creative_recommendations_json':compact(creative),'comparisons_json':compact(comps),'evidence_refs_json':compact(refs),'rationale':rationale}
def run(limit=None,output=None):
    reqs=read_csv(DATA/'marketing_requests.csv'); reqs=reqs[:limit] if limit else reqs; store=Store()
    try: rows=[plan(r,store) for r in reqs]
    finally: store.close()
    path=Path(output) if output else ROOT/'output.csv'
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=HEADER,lineterminator='\n'); w.writeheader(); w.writerows(rows)
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--limit',type=int); p.add_argument('--output'); a=p.parse_args(); print('wrote',len(run(a.limit,a.output)),'plans')
