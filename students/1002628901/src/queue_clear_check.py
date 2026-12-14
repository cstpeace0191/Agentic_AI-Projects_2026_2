"""Check what a rung change removes from the planned-action queue (agent/escalationladderreasoner.py:116-118)."""
import os, sys, io, contextlib
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
d = sys.argv[1]; os.chdir(d); sys.path.insert(0, d)
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt; plt.show = lambda *a, **k: None
from romancer.agent.escalationladderreasoner import EscalationLadderRung
orig = EscalationLadderRung.update_planned_actions
log = []
def patched(self, reasoner):
    pend = []
    for t, msg, _ in reasoner.planned_actions:
        aid = getattr(msg, 'action_id', None)
        pend.append((round(float(t), 1), aid if aid is not None else type(msg).__name__))
    log.append((reasoner.identity, round(float(reasoner.time), 1), self.name, sorted(pend, key=lambda p: p[0])))
    return orig(self, reasoner)
EscalationLadderRung.update_planned_actions = patched
import hotline_demo
with contextlib.redirect_stdout(io.StringIO()):
    hotline_demo.run_hotline()
for who, t, rung, pend in log:
    print(f"{who:4s} t={t:9.1f}s -> {rung:12s} cleared: {pend}")
