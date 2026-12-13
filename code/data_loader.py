"""Read challenge inputs and databases without changing source data."""
from pathlib import Path
import csv, sqlite3, json
ROOT=Path(__file__).resolve().parents[1]; DATA=ROOT/'dataset'
def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))
class Store:
    def __init__(self):
        self.db={}
        for name in ('case_scopes','ad_limits','ads','delivery_report','outcome_reports','secondary_reports','ab_tests','video_segment_metrics'):
            c=sqlite3.connect(f"file:{(DATA/(name+'.sqlite')).resolve()}?mode=ro",uri=True); c.row_factory=sqlite3.Row; self.db[name]=c
    def q(self,db,sql,args=()): return [dict(r) for r in self.db[db].execute(sql,args)]
    def close(self):
        for c in self.db.values(): c.close()
def compact(obj): return json.dumps(obj,ensure_ascii=False,separators=(',',':'))
