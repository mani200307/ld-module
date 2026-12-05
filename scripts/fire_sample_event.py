"""Queue the sample leave-capacity event and run the one-shot listener."""
import sys,uuid,subprocess,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ldpipe.engine.events import enqueue_event
key='EV-MAKE-'+uuid.uuid4().hex[:8]
event={'event_id':key,'idempotency_key':key,'employee_id':'EMP-2001','event_type':'CAPACITY_OVERRIDE','starts_at':'2027-01-04','ends_at':'2027-01-31','capacity_hours':1.5}
enqueue_event(event)
subprocess.run([sys.executable,'-m','ldpipe.engine.listener','--once'],cwd=ROOT,env={**os.environ,'PYTHONPATH':'src'},check=True)
