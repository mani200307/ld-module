"""Canonical pure feature formulas; no feature formulas belong elsewhere."""
from datetime import date
from math import sqrt,log
from typing import Any

def _level_map(skills):
    if isinstance(skills,dict): return {str(k):float(v or 0) for k,v in skills.items() if v is not None}
    return {str(x.get('skill')):float(x.get('level') or 0) for x in (skills or []) if x and x.get('skill')}
def _cosine(a:str,b:str)->float:
    ta=a.lower().split(); tb=b.lower().split(); vocab=set(ta)|set(tb)
    if not vocab: return 0.0
    def vector(tokens):
        return {term:tokens.count(term)*log(3/(1+int(term in ta and term in tb))) for term in vocab}
    va=vector(ta); vb=vector(tb); dot=sum(va[k]*vb[k] for k in vocab)
    den=sqrt(sum(v*v for v in va.values())*sum(v*v for v in vb.values()))
    return dot/den if den else 0.0
def jd_skill_coverage(current_skills,required_skills,as_of:date)->float:
    req=_level_map(required_skills); cur=_level_map(current_skills); den=sum(req.values())
    return sum(min(cur.get(k,0),v) for k,v in req.items())/den if den else 0.0
def jd_semantic_similarity(resume_text:str,jd_text:str,as_of:date)->float: return _cosine(resume_text,jd_text)
def interview_strength(strength_scores,as_of:date)->float:
    vals=[float(x) for x in (strength_scores or [])]; return sum(vals)/len(vals) if vals else 0.0
def improvement_severity(improvement_scores,as_of:date)->float:
    vals=[1.0-min(1.0,max(0.0,float(x)/5.0)) for x in (improvement_scores or [])]; return sum(vals)/len(vals) if vals else 0.0
def unsaid_responsibility_delta(items,as_of:date)->int: return sum(1 for x in (items or []) if x.get('relation') in {'new_unsaid','conflicting'})
def promotion_readiness_gap(current_levels,target_levels,as_of:date)->float:
    target=_level_map(target_levels); cur=_level_map(current_levels); return sum(max(0,v-cur.get(k,0)) for k,v in target.items())/len(target) if target else 0.0
def stack_delta(current_stack,target_stack,as_of:date)->int: return len(set(target_stack or [])-set(current_stack or []))
def ramp_urgency(required_learning_hours:int,days_until_deadline:int,weekly_available_hours:float,as_of:date)->float:
    return min(1.0,max(0.0,required_learning_hours/max(1,days_until_deadline*weekly_available_hours/7)))
def weekly_available_hours(calendar_available_hours:float,approved_leave_hours:float,blocked_work_hours:float,weekly_cap:float,as_of:date)->float:
    return max(0.0,min(weekly_cap,calendar_available_hours-approved_leave_hours-blocked_work_hours))
def high_load_weeks(weeks,as_of:date)->int:
    return sum(1 for w in (weeks or []) if float(w.get('workload_hours',0))>0.8*float(w.get('weekly_capacity_hours',0)))
def load_factor(weeks,as_of:date)->float:
    rows=list(weeks or [])
    return sum(min(1,float(w.get('workload_hours',0))/float(w.get('weekly_capacity_hours',0))) if float(w.get('weekly_capacity_hours',0))>0 else 1 for w in rows)/len(rows) if rows else 0.0
def prerequisite_depth(module_id:str,prerequisites:dict[str,list[str]],as_of:date)->int:
    def depth(node,seen):
        if node in seen: raise ValueError('Prerequisite cycle')
        parents=prerequisites.get(node,[]); return 0 if not parents else 1+max(depth(p,seen|{node}) for p in parents)
    return depth(module_id,set())
def capacity_ratio(weekly_hours:float,planned_hours:float,as_of:date)->float: return weekly_hours/max(1.0,planned_hours)

FEATURES={name:globals()[name] for name in ('jd_skill_coverage','jd_semantic_similarity','interview_strength','improvement_severity','unsaid_responsibility_delta','promotion_readiness_gap','stack_delta','ramp_urgency','weekly_available_hours','high_load_weeks','load_factor','prerequisite_depth','capacity_ratio')}

def compute_all(source:dict[str,Any],as_of:date)->dict[str,float|int]:
    """Compute all registered features from a Silver-derived snapshot."""
    def value(key,default): return source.get(key) if source.get(key) is not None else default
    weeks=value('weeks',[]); capacity=weekly_available_hours(value('calendar_available_hours',6),value('approved_leave_hours',0),value('blocked_work_hours',0),value('weekly_cap',6),as_of)
    return {
      'jd_skill_coverage':jd_skill_coverage(value('current_skills',{}),value('required_skills',{}),as_of),
      'jd_semantic_similarity':jd_semantic_similarity(value('resume_text',''),value('jd_text',''),as_of),
      'interview_strength':interview_strength(value('strength_scores',[]),as_of),
      'improvement_severity':improvement_severity(value('improvement_scores',[]),as_of),
      'unsaid_responsibility_delta':unsaid_responsibility_delta(value('unsaid_items',[]),as_of),
      'promotion_readiness_gap':promotion_readiness_gap(value('current_levels',{}),value('target_levels',{}),as_of),
      'stack_delta':stack_delta(value('current_stack',[]),value('target_stack',[]),as_of),
      'ramp_urgency':ramp_urgency(value('required_learning_hours',0),value('days_until_deadline',1),capacity,as_of),
      'weekly_available_hours':capacity,
      'high_load_weeks':high_load_weeks(weeks,as_of),
      'load_factor':load_factor(weeks,as_of),
      'prerequisite_depth':prerequisite_depth(value('module_id','M01'),value('prerequisites',{}),as_of),
      'capacity_ratio':capacity_ratio(capacity,value('planned_hours',1),as_of),
    }
