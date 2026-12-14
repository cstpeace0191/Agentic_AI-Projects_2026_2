"""Verification runner for the ROMANCER hotline demo (commit 8c939e2).
No repository file is modified: the demo directory is copied, the import shim is installed,
and the demo's own run_hotline() is called. Each processed watchlist item is printed with its
exact simulation time and, when the item carries it, the acting agent's amygdala state.
usage: python run_hotline_traced.py <copied demo dir> <mode>
modes: main | plain | default-amyg | cbr-run | joker
"""
import os, sys, traceback
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
demo_dir, mode = sys.argv[1], sys.argv[2]
os.chdir(demo_dir); sys.path.insert(0, demo_dir)
import builtins
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.show = lambda *a, **k: None
import hotline_demo
from casebasedreasoner.escalationladderreasoner import EscalationLadderCBR
from casebasedreasoner.MOP_comparer_sorter import HLRComparerSorter
from romancer.supervisor.singlethreadsupervisor import SingleThreadSupervisor
from romancer.environment.singlethreadenvironment import SingleThreadEnvironment

def traced_print(*args, **kw):
    if len(args) == 1 and hasattr(args[0], 'time') and hasattr(args[0], 'process'):
        it = args[0]
        s = str(it).strip()
        p = getattr(it, 'params', None)
        extra = ''
        if p is not None and hasattr(p, 'current_pbf'):
            extra = (f" | P={p.current_pbf:.4f} fight={p.current_fight:.2f} flight={p.current_flight:.2f}"
                     f" freeze={p.current_freeze:.2f} D={p.current_dominant_response}")
        builtins.print(f"t={float(it.time):9.1f}s | {s}{extra}", **kw)
    else:
        builtins.print(*args, **kw)
hotline_demo.print = traced_print

def new_cbr():
    sup = SingleThreadSupervisor(); env = SingleThreadEnvironment(sup, None, None)
    return EscalationLadderCBR(env, 0.0, comparer_sorter=HLRComparerSorter())

try:
    if mode == 'plain':
        hotline_demo.run_hotline()
    elif mode == 'main':
        b, r = new_cbr(), new_cbr()
        hotline_demo.run_hotline(blue_elcbr=b, red_elcbr=r, blue_train_elcbr=True, red_train_elcbr=True)
        print('blue CBR scenarios after training:', len(b.mops) if hasattr(b, 'mops') else 'n/a')
    elif mode == 'default-amyg':
        # Amygdala class defaults (amygdala.py:35): P0=0.0001, H=38400, Pmax=1.0, theta=1.0, F/F/F=0
        hotline_demo.run_hotline(
            blue_initial_fight=0.0, blue_initial_flight=0.0, blue_initial_freeze=0.0,
            blue_initial_pbf=0.0001, blue_pbf_halflife=38400.0, blue_max_pbf=1.0, blue_response_threshhold=1.0,
            red_initial_fight=0.0, red_initial_flight=0.0, red_initial_freeze=0.0,
            red_initial_pbf=0.0001, red_pbf_halflife=38400.0, red_max_pbf=1.0, red_response_threshhold=1.0)
    elif mode == 'joker':
        from romancer.agent.amygdala import Amygdala_Loki
        hotline_demo.run_hotline(blue_amyg=Amygdala_Loki)
    elif mode == 'cbr-run':
        b, r = new_cbr(), new_cbr()
        print('=== pass 1: train both ELCBRs with the rule reasoner (as __main__) ===')
        hotline_demo.run_hotline(blue_elcbr=b, red_elcbr=r, blue_train_elcbr=True, red_train_elcbr=True)
        print('=== pass 2: Blue decides with its ELCBR (hotline_demo.py:225, commented out in the repo) ===')
        hotline_demo.run_hotline(blue_elcbr=b, red_elcbr=r, blue_train_elcbr=False, blue_run_elcbr=True)
    else:
        raise SystemExit('unknown mode')
except Exception:
    traceback.print_exc()
    sys.exit(3)
