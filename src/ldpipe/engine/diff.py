"""Timeline diffs and version-safe rollback helpers."""
import copy,hashlib,json
from typing import Any
def timeline_diff(before:dict[str,Any],after:dict[str,Any],event:dict[str,Any],capacity_before:float,capacity_after:float)->dict[str,Any]:
    old={m['module_id']:m for m in before['modules']}; new={m['module_id']:m for m in after['modules']}; changes=[]
    for mid in sorted(set(old)|set(new)):
        if mid not in old: changes.append({'module_id':mid,'field':'module','old_value':None,'new_value':new[mid],'reason':event['event_id']})
        elif mid not in new: changes.append({'module_id':mid,'field':'deferred','old_value':old[mid],'new_value':None,'reason':event['event_id']})
        else:
            for field in ('start_date','end_date'):
                if old[mid].get(field)!=new[mid].get(field): changes.append({'module_id':mid,'field':field,'old_value':old[mid].get(field),'new_value':new[mid].get(field),'reason':event['event_id']})
            if old[mid].get('rubric',{}).get('checkpoint_date')!=new[mid].get('rubric',{}).get('checkpoint_date'):
                changes.append({'module_id':mid,'field':'checkpoint_date','old_value':old[mid].get('rubric',{}).get('checkpoint_date'),'new_value':new[mid].get('rubric',{}).get('checkpoint_date'),'reason':event['event_id']})
    content=json.dumps(after,sort_keys=True,separators=(',',':'))
    return {'diff_id':f"DIFF-{event['event_id']}",'employee_id':after['employee_id'],'plan_id':after['plan_id'],'event_id':event['event_id'],'from_version':before['version'],'to_version':after['version'],'status':after['status'],'changes':changes,'modules_deferred':after.get('deferred_modules',[]),'capacity_before':capacity_before,'capacity_after':capacity_after,'versions':after['versions'],'content_hash':hashlib.sha256(content.encode()).hexdigest()}
def rollback_snapshot(target:dict[str,Any],new_version:int)->dict[str,Any]:
    restored=copy.deepcopy(target); restored['version']=new_version; restored['plan_id']=f"PLAN-{target['employee_id']}-v{new_version}"; restored['status']='DRAFT'; return restored
