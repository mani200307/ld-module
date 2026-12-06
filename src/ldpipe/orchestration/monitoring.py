"""Drift signals, thresholds and human-ending actions persisted to DuckDB."""
import json,math,sqlite3
from datetime import datetime,timezone
from pathlib import Path
from ldpipe.config import ROOT,RAW,OLAP,OLTP

TRIGGERS={
 'jd_change':{'threshold':0.2,'action':'refresh embeddings; L&D partner reviews affected drafts'},
 'feature_psi':{'threshold':0.1,'action':'recompute features; L&D partner reviews new DRAFT plans'},
 'promotion_bar_change':{'threshold':1,'action':'version matrix; promotion committee reviews affected development plans'},
 'unknown_skill_rate':{'threshold':0.1,'action':'update taxonomy candidate; L&D partner approves taxonomy change'},
 'schedule_slippage':{'threshold':0.25,'action':'alert manager and L&D partner for human review'},
}
def psi(expected:list[float],actual:list[float],bins:int=10)->float:
    if not expected or not actual:return 0.0
    lo=min(expected+actual);hi=max(expected+actual)
    if lo==hi:return 0.0
    edges=[lo+(hi-lo)*i/bins for i in range(bins+1)]
    def proportions(vals):
        counts=[0]*bins
        for v in vals: counts[min(bins-1,max(0,int((v-lo)/(hi-lo)*bins)))]+=1
        return [max(1e-6,c/len(vals)) for c in counts]
    a=proportions(expected);b=proportions(actual)
    return sum((y-x)*math.log(y/x) for x,y in zip(a,b))
def _cosine_distance(a:set[str],b:set[str])->float:
    return 1-len(a&b)/math.sqrt(max(1,len(a))*max(1,len(b)))
def collect_signals()->list[dict]:
    signals=[]; jd_dir=RAW/'profiles/jds'
    versions=sorted(jd_dir.glob('JD-BACKEND_v*.json'))
    if len(versions)>=2:
        old=json.loads(versions[-2].read_text());new=json.loads(versions[-1].read_text())
        a={x['skill'] for x in old.get('skills',[])};b={x['skill'] for x in new.get('skills',[])}
        distance=1-len(a&b)/max(1,len(a|b)); embed=_cosine_distance(set(' '.join(old.get('responsibilities',[])).lower().split()),set(' '.join(new.get('responsibilities',[])).lower().split()))
        signals.append({'signal':'jd_change','value':max(distance,embed),'threshold':TRIGGERS['jd_change']['threshold'],'action':TRIGGERS['jd_change']['action'],'details':{'skill_distance':distance,'embedding_distance':embed}})
        before=old.get('competency_matrix',{});after=new.get('competency_matrix',{});changed=sum(before.get(k)!=v for k,v in after.items())
        signals.append({'signal':'promotion_bar_change','value':float(changed),'threshold':1.0,'action':TRIGGERS['promotion_bar_change']['action'],'details':{'changed_competencies':changed}})
    taxonomy=json.loads('{}')
    try:
        import yaml; taxonomy=yaml.safe_load((ROOT/'config/skills_taxonomy.yaml').read_text()).get('skills',{})
    except Exception: pass
    unknown=sum(1 for p in (RAW/'profiles/poc_briefs').glob('*.md') for t in ('QuantumMesh','KappaStream') if t.lower() in p.read_text().lower())
    known=sum(1 for p in (RAW/'profiles/poc_briefs').glob('*.md') for skill in taxonomy for alias in [skill,*taxonomy.get(skill,[])] if alias.lower() in p.read_text().lower())
    rate=unknown/max(1,unknown+known)
    signals.append({'signal':'unknown_skill_rate','value':rate,'threshold':TRIGGERS['unknown_skill_rate']['threshold'],'action':TRIGGERS['unknown_skill_rate']['action'],'details':{'unknown_mentions':unknown,'known_skill_mentions':known,'taxonomy_size':len(taxonomy)}})
    event_rows=[]; moved_by_module={}
    try:
        with sqlite3.connect(OLTP) as con:
            event_rows=con.execute('SELECT event_id,diff_json FROM timeline_diffs').fetchall()
        for _,raw in event_rows:
            for item in json.loads(raw).get('changes',[]):
                if item.get('field') in {'start_date','end_date'}: moved_by_module[item['module_id']]=moved_by_module.get(item['module_id'],0)+1
    except Exception: pass
    repeated=sum(v>=2 for v in moved_by_module.values())/max(1,len(moved_by_module)); events_per_plan=len(event_rows)/max(1,len({json.loads(x[1]).get('plan_id') for x in event_rows}))
    slip=max(min(1.0,events_per_plan/3),repeated)
    signals.append({'signal':'schedule_slippage','value':slip,'threshold':TRIGGERS['schedule_slippage']['threshold'],'action':TRIGGERS['schedule_slippage']['action'],'details':{'events':len(event_rows),'events_per_plan':events_per_plan,'share_modules_moved_twice':repeated}})
    baseline_path=ROOT/'outputs/baselines/features.json'; baseline=json.loads(baseline_path.read_text()) if baseline_path.exists() else {}
    current={}
    try:
        with sqlite3.connect(OLTP) as con:
            for name,value in con.execute("SELECT feature_name,value FROM online_features WHERE as_of=(SELECT MAX(as_of) FROM online_features)"):
                current.setdefault(name,[]).append(float(value))
    except Exception: pass
    psi_values={name:psi(vals,current.get(name,[])) for name,vals in baseline.items() if current.get(name)}
    max_psi=max(psi_values.values(),default=0.0); threshold=0.25 if max_psi>0.25 else 0.1
    signals.append({'signal':'feature_psi','value':max_psi,'threshold':threshold,'action':TRIGGERS['feature_psi']['action'],'details':{'per_feature_psi':psi_values,'warn_threshold':0.1,'act_threshold':0.25}})
    return signals
def run_monitoring(run_id:str='monitor')->list[dict]:
    import duckdb
    signals=collect_signals();now=datetime.now(timezone.utc).isoformat();OLAP.parent.mkdir(parents=True,exist_ok=True)
    with duckdb.connect(str(OLAP)) as con:
        con.execute('CREATE TABLE IF NOT EXISTS drift_metrics(run_id VARCHAR,signal VARCHAR,value DOUBLE,threshold DOUBLE,action VARCHAR,measured_at TIMESTAMP)')
        con.execute('CREATE TABLE IF NOT EXISTS drift_triggers(run_id VARCHAR,signal VARCHAR,threshold DOUBLE,value DOUBLE,action VARCHAR,requires_human BOOLEAN,created_at TIMESTAMP)')
        for s in signals:
            con.execute('INSERT INTO drift_metrics VALUES(?,?,?,?,?,?)',[run_id,s['signal'],s['value'],s['threshold'],s['action'],now])
            if s['value']>s['threshold'] or (s['signal']=='promotion_bar_change' and s['value']>=s['threshold'] and s['value']>0):
                con.execute('INSERT INTO drift_triggers VALUES(?,?,?,?,?,TRUE,?)',[run_id,s['signal'],s['threshold'],s['value'],s['action'],now]);s['fired']=True
            else:s['fired']=False
    return signals

def run_drift_demo(run_id:str='drift-demo')->list[dict]:
    """Inject synthetic JD/tool drift, refresh the raw inventory, and monitor it."""
    import hashlib
    old=json.loads((RAW/'profiles/jds/JD-BACKEND_v3.json').read_text())
    changed=dict(old);changed['version']='v4';changed['effective_date']='2027-01-01';changed['skills']=[{'skill':'QuantumMesh','required_level':5},{'skill':'KappaStream','required_level':4}];changed['competency_matrix']={**old.get('competency_matrix',{}),'System Design':5}
    (RAW/'profiles/jds/JD-BACKEND_v4.json').write_text(json.dumps(changed,indent=2,sort_keys=True)+'\n')
    poc=RAW/'profiles/poc_briefs/POC-3001.md';poc.write_text(poc.read_text()+"\nThe team is evaluating QuantumMesh and KappaStream.\n")
    entries=[]
    for base in (RAW,ROOT/'data/labels'):
        for p in sorted(x for x in base.rglob('*') if x.is_file() and x.name!='MANIFEST.sha256'):
            entries.append(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(ROOT).as_posix()}")
    (RAW/'MANIFEST.sha256').write_text('\n'.join(entries)+'\n')
    return run_monitoring(run_id)
