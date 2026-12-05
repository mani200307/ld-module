"""Run lineage and deterministic plan reproduction helpers."""
import hashlib,json,sqlite3
from pathlib import Path
from ldpipe.config import ROOT,OLTP
def lineage(plan_id:str,path:Path=OLTP)->dict:
    with sqlite3.connect(path) as con:
        con.row_factory=sqlite3.Row
        p=con.execute('SELECT * FROM plans WHERE plan_id=?',(plan_id,)).fetchone()
        if not p: raise KeyError(plan_id)
        return {'plan_id':plan_id,'dataset_hash':p['dataset_hash'],'feature_version':p['feature_version'],'rules_version':p['rules_version'],'scoring_version':p['scoring_version'],'plan_version':p['version'],'employee_id':p['employee_id']}
def reproduce_plan(employee_id:str,manifest:dict)->dict:
    from ldpipe.engine.planner import generate_plan
    plan=generate_plan(employee_id); expected=manifest.get('plan_hashes',{}).get(employee_id)
    path=ROOT/'outputs/plans'/f'{employee_id}_v1.json'
    saved=json.loads(path.read_text()) if path.exists() else None
    byte_equal=(json.dumps(plan,indent=2,sort_keys=True)+'\n').encode()==(json.dumps(saved,indent=2,sort_keys=True)+'\n').encode() if saved else False
    return {'plan':plan,'expected_hash':expected,'actual_hash':plan['content_hash'],'hash_equal':expected==plan['content_hash'] if expected else None,'byte_equal':byte_equal}
def plan_hash(plan:dict)->str: return hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest()
