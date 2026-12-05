"""Contextual rubric creation and validation."""
from datetime import date,timedelta
from typing import Any

def build_rubric(module:dict[str,Any],templates:list[dict[str,Any]],reviewer_role:str,reviewer_id:str,checkpoint:date)->dict[str,Any]:
    family=module['title'].split()[0].lower()
    template=next((t for t in templates if t.get('family')==family),templates[0] if templates else None)
    if template is None: raise ValueError(f"No rubric template for {module['module_id']}")
    criteria=template['criteria']; total=sum(float(x['weight']) for x in criteria)
    if abs(total-1.0)>1e-9: raise ValueError('Rubric criterion weights must sum to 1')
    return {"rubric_id":f"R-{module['module_id']}","version":template['version'],"hands_on_task":template['hands_on_task']+f" in {module['title']}","criteria":criteria,"pass_threshold":float(template['pass_threshold']),"reviewer_role":reviewer_role,"reviewer_id":reviewer_id,"evidence_required":["working artifact or demo","reviewer scorecard"],"checkpoint_date":checkpoint.isoformat()}
