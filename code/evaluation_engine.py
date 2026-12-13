"""Structural and deterministic constraint checks for generated plans."""
import csv,json,sqlite3
from pathlib import Path
from data_loader import DATA,ROOT,read_csv
from main import HEADER
def evaluate(path=ROOT/'output.csv'):
    requests=read_csv(DATA/'marketing_requests.csv'); request_by_id={r['case_id']:r for r in requests}; expected=set(request_by_id)
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        rd=csv.DictReader(f); header=rd.fieldnames; rows=list(rd)
    verdict=[]; errors=[]
    ids=[r['case_id'] for r in rows]
    if header!=HEADER: errors.append('header mismatch')
    if len(rows)!=len(expected):errors.append(f'row count {len(rows)} != {len(expected)}')
    if set(ids)!=expected:errors.append('case ID coverage mismatch')
    if len(ids)!=len(set(ids)):errors.append('duplicate case IDs')
    scopes_db=sqlite3.connect(f"file:{(DATA/'case_scopes.sqlite').resolve()}?mode=ro",uri=True)
    ads_db=sqlite3.connect(f"file:{(DATA/'ads.sqlite').resolve()}?mode=ro",uri=True)
    for row in rows:
        local=[]
        for col in HEADER:
            if col.endswith('_json'):
                try:
                    val=json.loads(row[col]); assert isinstance(val,list) and all(isinstance(x,dict) for x in val)
                except Exception:local.append(f'invalid {col}')
        try:
            budget=float(request_by_id[row['case_id']]['budget_usd'])
            alloc=json.loads(row['allocations_json']); leftover=float(row['unallocated_budget_usd'])
            if round(sum(float(x['allocation_usd']) for x in alloc)+leftover,2)!=round(budget,2):local.append('budget reconciliation failed')
            for x in alloc:
                sid=x['scope']['scope_id']; ad=x['ad_variant_id']; amount=float(x['allocation_usd'])
                scope=scopes_db.execute('SELECT eligible,max_spend_usd FROM case_scopes WHERE case_id=? AND scope_id=?',(row['case_id'],sid)).fetchone()
                if not scope or scope[0]!=1:local.append(f'ineligible/unknown scope {sid}')
                elif scope[1] is not None and amount>scope[1]+1e-6:local.append(f'scope cap exceeded {sid}')
                if not ads_db.execute("SELECT 1 FROM ads WHERE ad_id=? AND campaign_id=? AND ad_source='campaign'",(ad,request_by_id[row['case_id']]['campaign_id'])).fetchone():local.append(f'ineligible ad {ad}')
                if amount<0:local.append('negative allocation')
            refs=json.loads(row['evidence_refs_json'])
            if alloc and not refs:local.append('funded plan has no cited evidence')
        except Exception:local.append('budget validation failed')
        verdict.append((row['case_id'],local))
    scopes_db.close(); ads_db.close()
    out=ROOT/'code'/'evaluation'/'evaluation.md'; out.parent.mkdir(exist_ok=True)
    with out.open('w',encoding='utf-8',newline='\n') as f:
        f.write('# Evaluation results\n\n'); f.write(f'Requests: {len(rows)}. Global errors: {errors or "none"}.\n\n')
        for cid,issues in verdict:f.write(f'- `{cid}`: {"FAIL — " + "; ".join(issues) if issues else "PASS — output structure and budget reconcile"}\n')
    return errors,verdict
if __name__=='__main__':
    e,v=evaluate(); print('global errors:',e,'case failures:',sum(bool(x) for _,x in v))
