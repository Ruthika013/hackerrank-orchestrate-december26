"""Flask dashboard for the December Orchestrate marketing agent."""
from __future__ import annotations
import csv, json, re, sqlite3, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path
from flask import Flask, abort, jsonify, make_response, render_template, request, send_from_directory
import pandas as pd

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'dataset'
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'code'))
from forecasting import forecast
from market_recommendation import rank_by_market
from risk_detection import risks
from client_report import build_client_report

PAGES=[
 ('overview','Overview Dashboard','◈'),('planner','Campaign Planner','✦'),('budget','Budget Optimization','↗'),('allocations','Ad Allocation','▦'),
 ('markets','Market Recommendations','⌖'),('analytics','Performance Analytics','⌁'),('creative','Creative Inspection','▣'),
 ('fatigue','Creative Fatigue Analysis','◷'),('forecast','Predictive Forecasting','⌁'),('ab-tests','A/B Testing','⇄'),
 ('video','Video Analytics','▷'),('risks','Risk Detection','△'),('explainability','Explainable AI','◎'),
 ('evaluation','Evaluation Centre','✓'),('data','500-Case Data Explorer','▤')]
PAGE_NAMES={p[0]:p[1] for p in PAGES}
NAV_SECTIONS=[('overview','Overview','01'),('campaigns','Campaigns & Ads','02'),('performance','Performance','03'),('cases','Cases & Validation','04')]
SECTION_PAGE_NAMES={slug:title for slug,title,_ in NAV_SECTIONS}
PAGE_NAMES.update(SECTION_PAGE_NAMES)
PAGE_SUBTITLES={
 'overview':'Your portfolio, upcoming decisions, and the next best action.',
 'campaigns':'Understand campaign goals, ads, evidence, and how budgets are allocated.',
 'performance':'Review observed campaign performance, experiments, and video evidence.',
 'cases':'Search requests, inspect citations, and validate the recorded plans.',
 'planner':'Review a recommendation, understand its evidence, and move to approval.',
 'budget':'See how the generated plans use each client budget.',
 'allocations':'Review funded ads and placements across the portfolio.',
 'markets':'Compare eligible markets against the client’s outcome and guardrail.',
 'analytics':'Explore observed delivery and outcome performance.',
 'creative':'Inspect the ads, copy, calls to action, and supplied media.',
 'fatigue':'Screen delivery history for possible engagement declines.',
 'forecast':'Review evidence-limited historical forecasts.',
 'ab-tests':'Inspect completed experiment assignments and results.',
 'video':'Explore observed playback and segment engagement.',
 'risks':'Review rule-based alerts before approving a plan.',
 'explainability':'Trace each recommendation back to its source records.',
 'evaluation':'Check the latest evaluator run and case verdicts.',
 'data':'Search and review the 500 scored requests.'}

def connect(name):
    path=DATA/f'{name}.sqlite'
    if not path.exists(): raise FileNotFoundError(path.name)
    c=sqlite3.connect(f'file:{path.resolve()}?mode=ro',uri=True); c.row_factory=sqlite3.Row; return c
def rows(db,sql,args=()):
    c=connect(db)
    try:return [dict(r) for r in c.execute(sql,args)]
    finally:c.close()
def frame_csv(name):
    path=DATA/name
    return pd.read_csv(path,dtype=str,keep_default_na=False) if path.exists() else pd.DataFrame()
def json_rows(path):
    if not path.exists():return []
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def parse_cell(value):
    try:return json.loads(value) if value else []
    except (ValueError,TypeError):return []
def get_request(case_id):
    f=frame_csv('marketing_requests.csv')
    if f.empty:return None
    hit=f[f.case_id.astype(str)==str(case_id)]
    if hit.empty:return None
    return hit.iloc[0].to_dict()
def output_row(case_id):
    return next((r for r in json_rows(ROOT/'output.csv') if r.get('case_id')==case_id),None)
def allocation_records():
    out=[]
    for r in json_rows(ROOT/'output.csv'):
        for a in parse_cell(r.get('allocations_json')):
            out.append({'case_id':r['case_id'],'ad_variant_id':a.get('ad_variant_id'),'scope_id':a.get('scope',{}).get('scope_id'),'allocation_usd':a.get('allocation_usd')})
    return out
def overview_data():
    req=frame_csv('marketing_requests.csv'); out=json_rows(ROOT/'output.csv'); alloc=allocation_records()
    delivery_summary=rows('delivery_report','SELECT COUNT(*) AS delivery_count,COALESCE(SUM(impressions),0) AS impressions,COALESCE(SUM(clicks),0) AS clicks,COALESCE(SUM(spend_usd),0) AS spend_usd FROM delivery_report')[0]
    requested=float(pd.to_numeric(req.get('budget_usd',pd.Series(dtype=float)),errors='coerce').fillna(0).sum()) if not req.empty else 0
    allocated=sum(float(a['allocation_usd'] or 0) for a in alloc)
    cases=len({r.get('case_id') for r in out}); eval_path=ROOT/'code/evaluation/evaluation.md'; eval_text=eval_path.read_text(encoding='utf-8') if eval_path.exists() else ''
    verdicts=re.findall(r'^- `([^`]+)`: (PASS|FAIL)',eval_text,re.M)
    planned={r['case_id']:r for r in out}; campaign_rows=[]
    if not req.empty:
        req=req.copy(); req['budget_num']=pd.to_numeric(req['budget_usd'],errors='coerce').fillna(0)
        for campaign,group in req.groupby('campaign_id',sort=True):
            campaign_cases=group['case_id'].astype(str).tolist(); campaign_out=[planned[x] for x in campaign_cases if x in planned]
            campaign_alloc=sum(sum(float(a.get('allocation_usd') or 0) for a in parse_cell(r.get('allocations_json'))) for r in campaign_out)
            brief=next((p.read_text(encoding='utf-8') for p in (DATA/'campaign_briefs').glob('*.md') if f'`{campaign}`' in p.read_text(encoding='utf-8')), '')
            heading=re.search(r'^#\s+(.+)$',brief,re.M)
            campaign_rows.append({'campaign_id':str(campaign),'name':heading.group(1).split(' · ')[0] if heading else str(campaign),'cases':len(group),'requested_budget_usd':float(group['budget_num'].sum()),'allocated_budget_usd':campaign_alloc,'unallocated_budget_usd':sum(float(r.get('unallocated_budget_usd') or 0) for r in campaign_out),'latest_as_of':str(group['as_of'].max())})
    latest_as_of=str(req['as_of'].max()) if not req.empty else None
    return {'requests':len(req),'campaigns':int(req.campaign_id.nunique()) if not req.empty else 0,'plans':cases,'requested_budget_usd':requested,'allocated_budget_usd':allocated,'unallocated_budget_usd':sum(float(r.get('unallocated_budget_usd') or 0) for r in out),'allocation_count':len(alloc),'evaluation_pass':sum(v=='PASS' for _,v in verdicts),'evaluation_fail':sum(v=='FAIL' for _,v in verdicts),'output_available':bool(out),'latest_as_of':latest_as_of,'campaign_list':campaign_rows,'delivery_summary':{**delivery_summary,'spend_usd':round(float(delivery_summary['spend_usd'] or 0),2)}}

def performance_data(campaign_id=None,date_from=None,date_to=None):
    deliveries=rows('delivery_report','SELECT * FROM delivery_report ORDER BY delivery_date,delivery_id')
    ads={r['ad_id']:r for r in rows('ads','SELECT ad_id,campaign_id,brand FROM ads')}
    selected=[]
    for d in deliveries:
        campaign=ads.get(d['ad_id'],{}).get('campaign_id')
        if campaign_id and campaign!=campaign_id:continue
        if date_from and d['delivery_date']<date_from:continue
        if date_to and d['delivery_date']>date_to:continue
        selected.append({**d,'campaign_id':campaign})
    latest_request_date=overview_data().get('latest_as_of') or '9999-12-31'
    cutoff=date_to or latest_request_date
    outcome_rows=rows('outcome_reports',"SELECT report_id,delivery_id,event,count,reported_on,settles_on FROM outcome_reports WHERE stage='outcome' AND reported_on<=? ORDER BY reported_on",(cutoff,))
    delivery_ids={d['delivery_id'] for d in selected}; latest={}
    for item in outcome_rows:
        if item['delivery_id'] not in delivery_ids:continue
        if item['settles_on'] and item['settles_on']>cutoff:continue
        latest[(item['delivery_id'],item['event'])]=item
    by_event={}
    delivery_by_id={d['delivery_id']:d for d in selected}
    for (delivery_id,event),outcome in latest.items():
        d=delivery_by_id[delivery_id]; key=(d['campaign_id'],event)
        item=by_event.setdefault(key,{'campaign_id':d['campaign_id'],'event':event,'spend_usd':0.0,'outcomes':0,'delivery_count':0,'source_records':0})
        item['spend_usd']+=float(d['spend_usd'] or 0); item['outcomes']+=int(outcome['count'] or 0); item['delivery_count']+=1; item['source_records']+=1
    event_rows=[]
    for item in by_event.values():
        item['cost_per_outcome']=round(item['spend_usd']/item['outcomes'],2) if item['outcomes'] else None
        item['spend_usd']=round(item['spend_usd'],2); event_rows.append(item)
    summary={'deliveries':len(selected),'impressions':sum(int(d['impressions'] or 0) for d in selected),'clicks':sum(int(d['clicks'] or 0) for d in selected),'spend_usd':round(sum(float(d['spend_usd'] or 0) for d in selected),2)}
    tests=rows('ab_tests','SELECT * FROM ab_tests WHERE reported_on<=? ORDER BY reported_on DESC LIMIT 1000',(cutoff,))
    tests=[{**t,'campaign_id':ads.get(delivery_by_id.get(t['delivery_id'],{}).get('ad_id',''),{}).get('campaign_id')} for t in tests if t['delivery_id'] in delivery_by_id]
    tests=[t for t in tests if t['campaign_id'] and (not campaign_id or t['campaign_id']==campaign_id)]
    test_by_delivery={}
    for t in tests:test_by_delivery.setdefault(t['delivery_id'],[]).append(t)
    arm_totals={}
    outcomes_by_delivery={}
    for (delivery_id,event),outcome in latest.items():outcomes_by_delivery.setdefault(delivery_id,[]).append((event,outcome))
    for t in tests:
        for event,outcome in outcomes_by_delivery.get(t['delivery_id'],[]):
            key=(t['comparison_id'],t['arm_id'],event)
            item=arm_totals.setdefault(key,{'comparison_id':t['comparison_id'],'arm_id':t['arm_id'],'campaign_id':t['campaign_id'],'event':event,'changed_element':t['changed_element'],'spend_usd':0.0,'outcomes':0,'delivery_count':0})
            d=delivery_by_id[delivery_id]; item['spend_usd']+=float(d['spend_usd'] or 0); item['outcomes']+=int(outcome['count'] or 0); item['delivery_count']+=1
    test_results=[]
    for item in arm_totals.values():
        item['cost_per_outcome']=round(item['spend_usd']/item['outcomes'],2) if item['outcomes'] else None
        item['spend_usd']=round(item['spend_usd'],2);test_results.append(item)
    paired={}
    for item in test_results:paired.setdefault((item['comparison_id'],item['event']),[]).append(item)
    comparisons=[]
    for (comparison_id,event),arms in paired.items():
        comparable=[x for x in arms if x['cost_per_outcome'] is not None]
        if len(comparable)>=2:
            best=min(comparable,key=lambda x:x['cost_per_outcome'])
            comparisons.append({'comparison_id':comparison_id,'event':event,'descriptive_observation':f"Lower observed cost per outcome: {best['arm_id']} ({best['cost_per_outcome']:.2f} USD)"})
    video=rows('video_segment_metrics','SELECT * FROM video_segment_metrics WHERE reported_on<=? ORDER BY reported_on DESC LIMIT 2000',(cutoff,))
    video_by_delivery={d['delivery_id']:d for d in selected}; videos=[]
    for v in video:
        d=video_by_delivery.get(v['delivery_id'])
        if d:videos.append({**v,'ad_id':d['ad_id'],'campaign_id':d['campaign_id'],'delivery_date':d['delivery_date']})
    return {'summary':summary,'events':sorted(event_rows,key=lambda x:(x['campaign_id'],x['event'])),'tests':tests,'test_results':test_results,'comparisons':comparisons,'videos':videos,'as_of':cutoff,'date_from':date_from,'date_to':date_to}

def case_detail(case_id):
    req=get_request(case_id)
    if req is None:return None
    scopes=rows('case_scopes','SELECT * FROM case_scopes WHERE case_id=? ORDER BY eligible DESC,scope_id',(case_id,))
    plan=output_row(case_id)
    brief=''
    for p in (DATA/'campaign_briefs').glob('*.md'):
        text=p.read_text(encoding='utf-8')
        if f"`{req['campaign_id']}`" in text:brief=text;break
    return {'request':req,'brief':brief,'scopes':scopes,'plan':plan,'allocations':parse_cell(plan.get('allocations_json')) if plan else [],'metrics':parse_cell(plan.get('decision_metrics_json')) if plan else [],'creative':parse_cell(plan.get('creative_recommendations_json')) if plan else [],'comparisons':parse_cell(plan.get('comparisons_json')) if plan else [],'evidence':parse_cell(plan.get('evidence_refs_json')) if plan else []}

def page_data(slug,case_id=None):
    req=get_request(case_id) if case_id else None
    if slug in ('planner','budget','allocations','markets','explainability') and case_id:
        detail=case_detail(case_id)
        if not detail:return {'warning':'Unknown case ID.'}
        if slug=='markets':
            q=req; candidates=[]
            secondary_limit=float(q['secondary_limit_pct'])
            for scope in detail['scopes']:
                if scope['eligible']!=1:continue
                ds=rows('delivery_report','SELECT * FROM delivery_report WHERE scope_id=? AND delivery_date<=?',(scope['scope_id'],q['as_of']))
                for d in ds:
                    o=rows('outcome_reports','SELECT count,reported_on,settles_on,report_id FROM outcome_reports WHERE delivery_id=? AND event=? AND stage=\'outcome\' AND reported_on<=? ORDER BY reported_on DESC LIMIT 1',(d['delivery_id'],q['success_event'],q['as_of']))
                    if o and (not o[0]['settles_on'] or o[0]['settles_on']<=q['as_of']):
                        sr=rows('secondary_reports','SELECT numerator,denominator,reported_on,settles_on,report_id FROM secondary_reports WHERE delivery_id=? AND metric=? AND reported_on<=? ORDER BY reported_on DESC LIMIT 1',(d['delivery_id'],q['secondary_metric'],q['as_of']))
                        ss=sr[0] if sr and (not sr[0]['settles_on'] or sr[0]['settles_on']<=q['as_of']) else None
                        rate=(100*ss['numerator']/ss['denominator']) if ss and ss['denominator'] else None
                        n=o[0]['count']; passes=None if rate is None else (rate<=secondary_limit if q['secondary_operator']=='<=' else rate>=secondary_limit)
                        candidates.append({'scope_id':scope['scope_id'],'country':scope['country'],'region':scope['region'],'platform':scope['platform'],'channel':scope['channel'],'ad_id':d['ad_id'],'spend_usd':d['spend_usd'],'outcomes':n,'cost_per_outcome':round(d['spend_usd']/n,4) if n else None,'secondary_metric':q['secondary_metric'],'secondary_rate_pct':round(rate,4) if rate is not None else None,'meets_secondary_limit':passes,'source_id':o[0]['report_id'],'secondary_source_id':ss['report_id'] if ss else None})
            return {'case':detail,'candidates':rank_by_market([dict(x,cpo=x['cost_per_outcome']) for x in candidates])}
        return {'case':detail}
    if slug=='overview':return overview_data()
    if slug in ('budget','allocations'):
        alloc=pd.DataFrame(allocation_records())
        return {'allocations':alloc.to_dict('records') if not alloc.empty else [],'summary':overview_data()}
    if slug=='analytics':
        return {'rows':rows('delivery_report','SELECT ad_id,scope_id,delivery_date,impressions,clicks,spend_usd,delivery_id FROM delivery_report ORDER BY delivery_date DESC LIMIT 1500')}
    if slug=='creative':return {'ads':rows('ads',"SELECT ad_id,campaign_id,brand,ad_copy,cta,media_path,ad_source FROM ads ORDER BY campaign_id,ad_id LIMIT 500")}
    if slug=='fatigue':
        ds=rows('delivery_report','SELECT ad_id,delivery_date,SUM(impressions) impressions,SUM(clicks) clicks,COUNT(*) deliveries FROM delivery_report GROUP BY ad_id,delivery_date ORDER BY ad_id,delivery_date')
        grouped={}
        for d in ds:grouped.setdefault(d['ad_id'],[]).append(d)
        result=[]
        for ad,series in grouped.items():
            if len(series)<4:continue
            half=max(1,len(series)//2); early_imp=sum(x['impressions'] for x in series[:half]); late_imp=sum(x['impressions'] for x in series[-half:]); early=sum(x['clicks'] for x in series[:half])/max(1,early_imp); late=sum(x['clicks'] for x in series[-half:])/max(1,late_imp)
            change=(late-early)/early*100 if early else None
            enough=early_imp>=1000 and late_imp>=1000
            status=('insufficient_sample' if not enough else ('possible_decline' if change is not None and change<=-20 else ('no_decline_observed' if change is not None else 'insufficient_baseline')))
            result.append({'ad_id':ad,'daily_points':len(series),'early_impressions':early_imp,'late_impressions':late_imp,'early_ctr_pct':round(early*100,4),'late_ctr_pct':round(late*100,4),'change_pct':round(change,2) if change is not None and enough else None,'status':status,'warning':'Descriptive CTR trend only; not proof of creative fatigue.'})
        return {'rows':result,'method':'First half versus last half of observed delivery dates; at least four daily observations and 1,000 impressions in each period; 20% decline threshold.'}
    if slug=='forecast':
        if not req:return {'warning':'Choose a case to forecast its qualifying event.'}
        q=req; scope_rows=rows('case_scopes','SELECT scope_id FROM case_scopes WHERE case_id=? AND eligible=1',(case_id,)); scope_ids={x['scope_id'] for x in scope_rows}
        deliveries=[x for x in rows('delivery_report','SELECT delivery_id,scope_id,delivery_date FROM delivery_report WHERE delivery_date<=?',(q['as_of'],)) if x['scope_id'] in scope_ids]
        delivery_dates={x['delivery_id']:x['delivery_date'] for x in deliveries}; delivery_ids=set(delivery_dates)
        settled=rows('outcome_reports',"SELECT delivery_id,count,reported_on,settles_on FROM outcome_reports WHERE event=? AND stage='outcome' AND reported_on<=? AND (settles_on IS NULL OR settles_on<=?) ORDER BY reported_on",(q['success_event'],q['as_of'],q['as_of']))
        vals=[x['count'] for x in settled if x['delivery_id'] in delivery_ids and x['count'] is not None]
        result=forecast(vals)
        return {'case_id':case_id,'event':q['success_event'],'as_of':q['as_of'],'forecast':result,'observations':len(vals),'observed_counts':vals,'warning':'Forecast is a historical mean only when five or more settled records exist; it is not a causal or budget-response model.'}
    if slug=='ab-tests':return {'rows':rows('ab_tests','SELECT * FROM ab_tests WHERE reported_on<=? ORDER BY reported_on DESC LIMIT 1000',(req['as_of'] if req else '9999-12-31',))}
    if slug=='video':
        cutoff=req['as_of'] if req else '9999-12-31'
        segments=rows('video_segment_metrics','SELECT * FROM video_segment_metrics WHERE reported_on<=? ORDER BY reported_on DESC LIMIT 1500',(cutoff,))
        delivery_index={x['delivery_id']:x for x in rows('delivery_report','SELECT delivery_id,ad_id,scope_id,delivery_date FROM delivery_report')}
        joined=[]
        for seg in segments:
            delivery=delivery_index.get(seg['delivery_id'])
            if delivery:joined.append({**seg,**delivery})
        if case_id:
            scope_ids={x['scope_id'] for x in rows('case_scopes','SELECT scope_id FROM case_scopes WHERE case_id=?',(case_id,))}
            joined=[x for x in joined if x['scope_id'] in scope_ids]
        return {'rows':joined}
    if slug=='risks':
        items=[]
        if not req:return {'warning':'Choose a case to inspect its allocation risks.','rows':items}
        detail=case_detail(case_id)
        for m in detail['metrics']:
            sec=m.get('secondary',{}); primary=m.get('primary',{})
            allocated=sum(float(x.get('allocation_usd') or 0) for x in detail['allocations'])
            detected=risks(primary.get('value'),sec.get('value'),allocated,float(req['budget_usd']))
            if sec.get('meets_limit') is False:detected.append('secondary_limit_failed')
            if primary.get('status') in ('pending','unavailable'):detected.append('primary_evidence_'+primary['status'])
            items.append({'ad_variant_id':m.get('ad_variant_id'),'scope':m.get('scope'),'risks':detected or ['no_rule_based_alert'],'secondary':sec,'primary':primary})
        return {'rows':items}
    if slug=='evaluation':
        path=ROOT/'code/evaluation/evaluation.md'; text=path.read_text(encoding='utf-8') if path.exists() else ''
        verdicts=[{'case_id':a,'status':b} for a,b in re.findall(r'^- `([^`]+)`: (PASS|FAIL)',text,re.M)]
        return {'summary':overview_data(),'verdicts':verdicts,'report_available':bool(text)}
    if slug=='data':return {'requests':frame_csv('marketing_requests.csv').to_dict('records')}
    return {'warning':'This view has no applicable evidence in the current dataset.'}

def create_app():
    app=Flask(__name__)
    @app.get('/')
    def home():return render_template('app.html',pages=PAGES,nav_sections=NAV_SECTIONS,current='overview',page_title=PAGE_NAMES['overview'],page_subtitle=PAGE_SUBTITLES['overview'],active_case=request.args.get('case_id',''))
    @app.get('/<slug>')
    def page(slug):
        if slug not in PAGE_NAMES:abort(404)
        return render_template('app.html',pages=PAGES,nav_sections=NAV_SECTIONS,current=slug,page_title=PAGE_NAMES[slug],page_subtitle=PAGE_SUBTITLES.get(slug,'Explore the project using supplied data and evidence.'),active_case=request.args.get('case_id',''))
    @app.get('/api/overview')
    def api_overview():return jsonify(overview_data())
    @app.get('/api/performance')
    def api_performance():return jsonify(performance_data(request.args.get('campaign') or None,request.args.get('date_from') or None,request.args.get('date_to') or None))
    @app.get('/api/campaigns')
    def api_campaigns():
        summary=overview_data(); campaign_id=request.args.get('campaign','').strip()
        campaigns=summary['campaign_list']
        ad_counts={r['campaign_id']:r['ad_count'] for r in rows('ads','SELECT campaign_id,COUNT(*) AS ad_count FROM ads GROUP BY campaign_id')}
        for campaign in campaigns:
            campaign['ad_count']=ad_counts.get(campaign['campaign_id'],0)
        selected=next((x for x in campaigns if x['campaign_id']==campaign_id),None)
        if selected:
            selected=dict(selected)
            selected['ads']=rows('ads','SELECT ad_id,campaign_id,brand,ad_copy,cta,media_path,ad_source FROM ads WHERE campaign_id=? ORDER BY ad_id',(campaign_id,))
            selected['brief']=''
            for brief_path in (DATA/'campaign_briefs').glob('*.md'):
                text=brief_path.read_text(encoding='utf-8')
                if f"`{campaign_id}`" in text:selected['brief']=text;break
        return jsonify({'campaigns':campaigns,'selected':selected})
    @app.get('/api/cases')
    def api_cases():
        f=frame_csv('marketing_requests.csv')
        if f.empty:return jsonify({'rows':[],'total':0})
        q=request.args.get('q','').strip().lower(); campaign=request.args.get('campaign',''); objective=request.args.get('objective',''); status=request.args.get('status',''); page=max(1,request.args.get('page',1,type=int)); size=min(100,max(1,request.args.get('size',25,type=int)))
        if q:f=f[f.astype(str).apply(lambda c:c.str.lower().str.contains(re.escape(q),na=False)).any(axis=1)]
        if campaign:f=f[f.campaign_id==campaign]
        if objective:f=f[f.objective==objective]
        if status:
            ready={r['case_id'] for r in json_rows(ROOT/'output.csv')}
            f=f[f.case_id.isin(ready if status=='ready' else set(frame_csv('marketing_requests.csv').case_id)-ready)]
        total=len(f); f=f.sort_values(request.args.get('sort','case_id'),ascending=request.args.get('direction','asc')!='desc',kind='stable') if request.args.get('sort','case_id') in f.columns else f
        data=f.iloc[(page-1)*size:page*size].to_dict('records')
        plans={r['case_id']:r for r in json_rows(ROOT/'output.csv')}
        for item in data:
            plan=plans.get(item['case_id']); item['plan_status']='ready' if plan else 'needs_plan'
            item['allocation_count']=len(parse_cell(plan.get('allocations_json'))) if plan else 0
            item['unallocated_budget_usd']=float(plan.get('unallocated_budget_usd') or 0) if plan else None
        return jsonify({'rows':data,'total':total,'page':page,'size':size,'campaigns':sorted(frame_csv('marketing_requests.csv').campaign_id.unique())})
    @app.get('/api/case-options')
    def api_case_options():
        f=frame_csv('marketing_requests.csv')
        return jsonify([{'case_id':r['case_id'],'campaign_id':r['campaign_id']} for r in f[['case_id','campaign_id']].to_dict('records')])
    @app.get('/api/case/<case_id>')
    def api_case(case_id):
        data=case_detail(case_id)
        if data is None:abort(404)
        return jsonify(data)
    @app.get('/api/page/<slug>')
    def api_page(slug):
        if slug not in PAGE_NAMES:abort(404)
        return jsonify(page_data(slug,request.args.get('case_id')))
    @app.post('/api/run/planner')
    def run_planner():return run_command([sys.executable,str(ROOT/'code/main.py')],'planner')
    @app.post('/api/run/evaluator')
    def run_evaluator():return run_command([sys.executable,str(ROOT/'code/evaluation_engine.py')],'evaluator')
    @app.get('/media/<path:filename>')
    def media(filename):
        if filename.startswith('media/'):filename=filename[6:]
        return send_from_directory(DATA/'media',filename)
    @app.get('/download/output.csv')
    def download_output():
        if not (ROOT/'output.csv').exists():abort(404)
        return send_from_directory(ROOT,'output.csv',as_attachment=True)
    @app.post('/download/client-report.pdf')
    def download_client_report():
        client_name=(request.form.get('client_name') or 'Client').strip()[:120]
        campaign_id=request.form.get('campaign_id','').strip()
        date_from=request.form.get('date_from','').strip(); date_to=request.form.get('date_to','').strip()
        try:
            from datetime import date
            if date_from:date.fromisoformat(date_from)
            if date_to:date.fromisoformat(date_to)
            if date_from and date_to and date_from>date_to:return 'Start date must be on or before end date.',400
        except ValueError:return 'Use valid YYYY-MM-DD dates.',400
        req=frame_csv('marketing_requests.csv')
        if campaign_id and not req.empty:req=req[req.campaign_id==campaign_id]
        if date_from and not req.empty:req=req[req.as_of>=date_from]
        if date_to and not req.empty:req=req[req.as_of<=date_to]
        request_rows=req.to_dict('records') if not req.empty else []
        ids={str(x.get('case_id','')) for x in request_rows}
        all_plans=json_rows(ROOT/'output.csv'); plans={r['case_id']:r for r in all_plans if r.get('case_id') in ids}
        eval_path=ROOT/'code/evaluation/evaluation.md'; eval_text=eval_path.read_text(encoding='utf-8') if eval_path.exists() else ''
        verdicts=dict(re.findall(r'^- `([^`]+)`: (PASS|FAIL)',eval_text,re.M))
        case_rows=[]; allocations=[]; rationales=[]
        for item in request_rows:
            cid=str(item.get('case_id','')); plan=plans.get(cid); allocs=parse_cell(plan.get('allocations_json')) if plan else []; refs=parse_cell(plan.get('evidence_refs_json')) if plan else []
            case_rows.append({'case_id':cid,'plan_status':'Generated' if plan else 'Missing','evaluator_status':verdicts.get(cid,'Not evaluated')})
            for a in allocs:allocations.append({'case_id':cid,'ad_variant_id':a.get('ad_variant_id',''),'scope_id':a.get('scope',{}).get('scope_id',''),'amount':a.get('allocation_usd',0),'evidence_ids':', '.join(x.get('source_id','') for x in refs if x.get('source_id'))})
            if plan and plan.get('rationale') and plan['rationale'] not in rationales:rationales.append(plan['rationale'])
        requested=sum(float(x.get('budget_usd') or 0) for x in request_rows)
        allocated=sum(float(a['amount'] or 0) for a in allocations)
        unallocated=sum(float(p.get('unallocated_budget_usd') or 0) for p in plans.values())
        portfolio=overview_data(); campaign_name='All campaigns'
        if campaign_id:
            campaign_name=next((x['name'] for x in portfolio['campaign_list'] if x['campaign_id']==campaign_id),campaign_id)
        if request_rows:
            campaign_names={x['campaign_id'] for x in request_rows}
            if len(campaign_names)==1:
                for brief_path in (DATA/'campaign_briefs').glob('*.md'):
                    brief=brief_path.read_text(encoding='utf-8')
                    if f"`{next(iter(campaign_names))}`" in brief:break
                else:brief=''
            else:brief=''
        else:brief=''
        report_summary={'requests':len(request_rows),'campaigns':len({x['campaign_id'] for x in request_rows}),'plans':len(plans),'requested_budget_usd':requested,'allocated_budget_usd':allocated,'unallocated_budget_usd':unallocated,'evaluation_pass':sum(verdicts.get(cid)=='PASS' for cid in ids),'evaluation_fail':sum(verdicts.get(cid)=='FAIL' for cid in ids),'latest_as_of':max((x.get('as_of','') for x in request_rows),default='')}
        campaign_reports=[]; names={x['campaign_id']:x['name'] for x in portfolio['campaign_list']}
        for cid in sorted({x.get('campaign_id','') for x in request_rows}):
            subset=[x for x in request_rows if x.get('campaign_id')==cid]; subids={str(x.get('case_id','')) for x in subset}; subplans=[plans[x] for x in subids if x in plans]
            suballoc=sum(float(a.get('allocation_usd') or 0) for p in subplans for a in parse_cell(p.get('allocations_json')))
            campaign_reports.append({'campaign_id':cid,'name':names.get(cid,cid),'requests':len(subset),'planned_cases':len(subplans),'requested_budget_usd':sum(float(x.get('budget_usd') or 0) for x in subset),'allocated_budget_usd':suballoc,'unallocated_budget_usd':sum(float(x.get('unallocated_budget_usd') or 0) for x in subplans)})
        perf=performance_data(campaign_id or None,date_from or None,date_to or None)
        section_names=['campaign','allocations','performance','ab_testing','video','validation','methodology','limitations']
        selected=request.form.getlist('sections'); selected=[x for x in selected if x in section_names] or section_names
        now=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        range_label=(date_from or 'start')+' to '+(date_to or 'latest') if date_from or date_to else 'All available request dates'
        payload={'client_name':client_name or 'Client','campaign_id':campaign_id,'campaign_name':campaign_name,'generated_at':now,'date_range':range_label,'summary':report_summary,'campaigns':campaign_reports,'brief':brief,'allocations':allocations,'rationales':rationales,'performance':perf['events'],'tests':perf['tests'],'test_results':perf['test_results'],'comparisons':perf['comparisons'],'videos':perf['videos'],'cases':case_rows,'sections':selected}
        pdf=build_client_report(payload)
        response=make_response(pdf); response.headers['Content-Type']='application/pdf'; response.headers['Content-Disposition']='attachment; filename="oranza-client-report.pdf"'
        return response
    @app.get('/download/client-data.csv')
    def download_client_data():
        req=frame_csv('marketing_requests.csv'); campaign_id=request.args.get('campaign','').strip(); date_from=request.args.get('date_from','').strip(); date_to=request.args.get('date_to','').strip()
        if campaign_id and not req.empty:req=req[req.campaign_id==campaign_id]
        if date_from and not req.empty:req=req[req.as_of>=date_from]
        if date_to and not req.empty:req=req[req.as_of<=date_to]
        ids={str(x) for x in req.get('case_id',[])}
        records=[r for r in json_rows(ROOT/'output.csv') if r.get('case_id') in ids]
        output=__import__('io').StringIO(newline=''); writer=csv.DictWriter(output,fieldnames=['case_id','allocations_json','unallocated_budget_usd','decision_metrics_json','creative_recommendations_json','comparisons_json','evidence_refs_json','rationale'],lineterminator='\n'); writer.writeheader(); writer.writerows(records)
        response=make_response(output.getvalue()); response.headers['Content-Type']='text/csv; charset=utf-8'; response.headers['Content-Disposition']='attachment; filename="oranza-campaign-data.csv"'; return response
    @app.get('/download/analysis-report.html')
    def download_analysis_report():
        summary=overview_data(); req=frame_csv('marketing_requests.csv')
        plans={r['case_id']:r for r in json_rows(ROOT/'output.csv')}
        eval_path=ROOT/'code/evaluation/evaluation.md'
        eval_text=eval_path.read_text(encoding='utf-8') if eval_path.exists() else ''
        verdicts=dict(re.findall(r'^- `([^`]+)`: (PASS|FAIL)',eval_text,re.M))
        case_rows=[]
        for item in req.to_dict('records') if not req.empty else []:
            case_id=str(item.get('case_id','')); plan=plans.get(case_id)
            allocations=parse_cell(plan.get('allocations_json')) if plan else []
            evidence=parse_cell(plan.get('evidence_refs_json')) if plan else []
            case_rows.append({
                'case_id':case_id,'campaign_id':item.get('campaign_id',''),
                'decision_deadline':item.get('decision_deadline',''),'as_of':item.get('as_of',''),
                'objective':str(item.get('objective','')).replace('_',' '),
                'requested_budget_usd':float(item.get('budget_usd') or 0),
                'allocated_budget_usd':sum(float(a.get('allocation_usd') or 0) for a in allocations),
                'unallocated_budget_usd':float(plan.get('unallocated_budget_usd') or 0) if plan else None,
                'allocation_count':len(allocations),'evidence_reference_count':len(evidence),
                'plan_status':'Generated' if plan else 'Missing','evaluator_status':verdicts.get(case_id,'Not evaluated')
            })
        for campaign in summary['campaign_list']:
            cases=[row for row in case_rows if row['campaign_id']==campaign['campaign_id']]
            campaign['planned_cases']=sum(row['plan_status']=='Generated' for row in cases)
            campaign['missing_plans']=sum(row['plan_status']=='Missing' for row in cases)
            campaign['evidence_references']=sum(row['evidence_reference_count'] for row in cases)
        response=make_response(render_template(
            'analysis_report.html',summary=summary,campaigns=summary['campaign_list'],
            cases=case_rows,generated_at=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC'),
            evaluation_available=bool(eval_text),output_available=(ROOT/'output.csv').exists()))
        response.headers['Content-Disposition']='attachment; filename=marketing-analysis-report.html'
        response.headers['Content-Type']='text/html; charset=utf-8'
        return response
    @app.get('/download/requests.csv')
    def download_requests():return send_from_directory(DATA,'marketing_requests.csv',as_attachment=True)
    return app

def run_command(command,label):
    try:
        result=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=300,check=False)
        if result.returncode:return jsonify({'ok':False,'task':label,'error':result.stderr[-4000:],'stdout':result.stdout[-2000:]}),500
        return jsonify({'ok':True,'task':label,'stdout':result.stdout[-4000:]})
    except subprocess.TimeoutExpired:return jsonify({'ok':False,'task':label,'error':'Command exceeded 300 seconds.'}),504

app=create_app()
if __name__=='__main__':app.run(host='127.0.0.1',port=5000,debug=False)
