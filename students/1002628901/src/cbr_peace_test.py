"""Defect 6/13 check: what the hotline ELCBR does when its decision would be rung 0 (Peace)
or one step below Peace. usage: python cbr_peace_test.py <copied demo dir>"""
import os, sys, io, contextlib, traceback
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
demo_dir = sys.argv[1]; os.chdir(demo_dir); sys.path.insert(0, demo_dir)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt; plt.show = lambda *a, **k: None
import hotline_demo
from hotline_percept import HotlineActionPercept, HotlineMessagePercept
from casebasedreasoner.escalationladderreasoner import EscalationLadderCBR
from casebasedreasoner.MOP_comparer_sorter import HLRComparerSorter
from romancer.supervisor.singlethreadsupervisor import SingleThreadSupervisor
from romancer.environment.singlethreadenvironment import SingleThreadEnvironment

def new_cbr():
    sup = SingleThreadSupervisor(); env = SingleThreadEnvironment(sup, None, None)
    return EscalationLadderCBR(env, 0.0, comparer_sorter=HLRComparerSorter())

b, r = new_cbr(), new_cbr()
with contextlib.redirect_stdout(io.StringIO()):
    hotline_demo.run_hotline(blue_elcbr=b, red_elcbr=r, blue_train_elcbr=True, red_train_elcbr=True)
print(f"[train] Blue ELCBR: stored scenarios={b.scenario_cnt}, skipped as duplicates={b.duplicate_scenario_cnt}")
print(f"[train] Red  ELCBR: stored scenarios={r.scenario_cnt}, skipped as duplicates={r.duplicate_scenario_cnt}")
elr = b.parent_elr
names = [rung.name for rung in elr.escalation_ladder.data]
print("[ladder]", names)

# Test A: decision at Peace (current_rung = 0) for a case far from every stored case (d > 400 -> keep rung 0)
far = [HotlineActionPercept(actor=6, action_taken=59) for _ in range(30)]
slots = b.make_scenario_slots(percepts=far, current_rung=0, next_rung=None)
res = b.make_decision(slots)
print(f"[A] make_decision at Peace for a distant case returned {res!r} (rule says: stay at rung 0)")
elr.cbr_run = True
elr.current_rung = elr.escalation_ladder.data[0]
elr.digested_percepts = far
try:
    rung, idx = elr.match_rung(max_time=86400.0, amygdala=None)
    print(f"[A] match_rung -> {rung.name} ({idx})")
except Exception as e:
    print(f"[A] match_rung raised {type(e).__name__}: {e}")
    print('    at', traceback.extract_tb(e.__traceback__)[-1].filename.split('romancer/')[-1] + ':' + str(traceback.extract_tb(e.__traceback__)[-1].lineno))

# Test B: one precedent that went down two rungs (Hot War -> Agitation); decide at Peace with 200 < d <= 400
c2 = new_cbr(); c2.parent_elr = elr
c2.add_ELRScenario([HotlineActionPercept(actor=6, action_taken=13)], current_rung=3, next_rung=1)
newcase = [HotlineActionPercept(actor=6, action_taken=13)] + [HotlineMessagePercept(messages=()) for _ in range(3)]
slots = c2.make_scenario_slots(percepts=newcase, current_rung=0, next_rung=None)
res = c2.make_decision(slots)
print(f"[B] make_decision at Peace, precedent 3->1, moderate distance returned {res!r} -> ladder.data[{res}] = {elr.escalation_ladder.data[res].name!r}")

# Test C: training never stores next_rung = 0 (make_scenario_slots line 254: `if next_rung:`)
s = b.make_scenario_slots(percepts=far, current_rung=1, next_rung=0)
print(f"[C] slots for a 1->0 de-escalation keep next_rung? {'next_rung' in s}; outcome = {s.get('outcome')}")
