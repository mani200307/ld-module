"""Capacity-constrained rescheduling that preserves prerequisites and work done."""
from datetime import date,timedelta
from typing import Any
from ldpipe.engine.diff import timeline_diff

def recalculate(plan:dict[str,Any],event:dict[str,Any],*,capacity_after:float,blocked_windows:list[tuple[date,date]]=None,what_if:bool=False)->tuple[dict[str,Any],dict[str,Any]]:
    import copy
    before=copy.deepcopy(plan); after=copy.deepcopy(plan); after['version']=plan['version']+1; after['plan_id']=f"PLAN-{plan['employee_id']}-v{after['version']}"
    after['status']='DRAFT'; modules=after['modules']; blocked_windows=blocked_windows or []
    start=min((date.fromisoformat(m['start_date']) for m in modules),default=date.fromisoformat(plan['as_of']))
    event_start=date.fromisoformat(event.get('starts_at') or start.isoformat()); event_end=date.fromisoformat(event.get('ends_at') or event_start.isoformat())
    if event['event_type'] in {'RELEASE_CRUNCH','LEAVE_APPROVED','TRAVEL'}: blocked_windows.append((event_start,event_end))
    cap=max(0.0,float(capacity_after)); cursor=start; week_hours={}; placed={}
    for item in modules:
        mid=item['module_id']; prereqs=[]
        # Prerequisite links are attached to plan module record by planner in the engine.
        # They are passed through as prerequisite_ids for deterministic rescheduling.
        prereqs=item.get('prerequisite_ids',[])
        if prereqs: cursor=max(cursor,max(date.fromisoformat(placed[p]['end_date']) for p in prereqs)+timedelta(days=1))
        if item.get('status')=='completed' or date.fromisoformat(item['end_date'])<event_start:
            placed[mid]=item; cursor=max(cursor,date.fromisoformat(item['end_date'])+timedelta(days=1)); continue
        duration=float(item.get('duration_hours',item.get('hours',2)))
        day=cursor
        for _ in range(365):
            weeks=max(1,int((duration+max(cap,0.01)-1e-9)//max(cap,0.01)))
            finish=day+timedelta(days=7*weeks-1)
            overlaps=[hi for lo,hi in blocked_windows if not (finish<lo or day>hi)]
            if overlaps: day=max(overlaps)+timedelta(days=1); continue
            week=day.isocalendar()[:2]; used=week_hours.get(week,0.0)
            first_chunk=min(duration,cap)
            if cap>0 and used+first_chunk<=cap+1e-9: break
            day+=timedelta(days=7)
        else: raise ValueError('No feasible schedule within 365 days')
        finish=day+timedelta(days=7*weeks-1)
        item['start_date']=day.isoformat(); item['end_date']=finish.isoformat()
        item['duration_hours']=duration
        remaining=duration; week_cursor=day
        while remaining>1e-9:
            week=week_cursor.isocalendar()[:2]; chunk=min(cap,remaining)
            week_hours[week]=week_hours.get(week,0.0)+chunk; remaining-=chunk; week_cursor+=timedelta(days=7)
        rubric=item.get('rubric',{}); rubric['checkpoint_date']=(finish+timedelta(days=1)).isoformat()
        placed[mid]=item; cursor=day
    deadline=event.get('deadline')
    if event['event_type'] in {'PROJECT_DEADLINE_SHIFT','POC_DEMO_MOVED'} and deadline:
        critical_end=max((date.fromisoformat(m['end_date']) for m in modules),default=start)
        if critical_end>date.fromisoformat(deadline):
            after['status']='AT_RISK'; after['at_risk_options']=[{"option":"extend_deadline","days":(critical_end-date.fromisoformat(deadline)).days,"tradeoff":"Moves delivery date"},{"option":"defer_non_critical","modules":after.get('deferred_modules',[]),"tradeoff":"Requires manager approval"},{"option":"add_reviewer_hours","hours":4,"tradeoff":"Requires SME capacity"}]
    cap_before=float(plan.get('features',{}).get('weekly_available_hours',6.0))
    diff=timeline_diff(before,after,event,cap_before,cap)
    if what_if: after=plan
    return after,diff
