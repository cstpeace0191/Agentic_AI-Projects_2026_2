"""Small checks for defects 4, 6, and 10 (report ch. 6.2 and 7.2).

Usage:  python defect_checks.py <ROMANCER copy>

Run it on the original copy and on the fixed copy and compare the output.
Each check calls the real ROMANCER code directly; nothing is simulated by hand.
"""
import importlib
import importlib.abc
import importlib.util
import os
import pathlib
import sys

if len(sys.argv) != 2:
    sys.exit(__doc__)
ROOT = pathlib.Path(sys.argv[1]).resolve()
DEMO = ROOT / 'demo' / 'hotline'
sys.path[:0] = [str(DEMO), str(ROOT / 'romancer'), str(ROOT / 'casebasedreasoner')]


class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Lets the original code (defect 1) import at all."""
    PREFIX = 'romancer.romancer'

    def find_spec(self, name, path, target=None):
        if name == self.PREFIX or name.startswith(self.PREFIX + '.'):
            return importlib.util.spec_from_loader(name, self)
        return None

    def create_module(self, spec):
        return importlib.import_module('romancer' + spec.name[len(self.PREFIX):])

    def exec_module(self, module):
        pass


sys.meta_path.insert(0, _Alias())
import matplotlib  # noqa: E402
matplotlib.use('Agg')
os.chdir(DEMO)

from romancer.supervisor.singlethreadsupervisor import SingleThreadSupervisor  # noqa: E402
from romancer.environment.singlethreadenvironment import SingleThreadEnvironment  # noqa: E402
from romancer.agent.amygdala import Amygdala, UpdateAmygdalaParameters  # noqa: E402
from casebasedreasoner.escalationladderreasoner import EscalationLadderCBR  # noqa: E402
from casebasedreasoner.MOP_comparer_sorter import HLRComparerSorter  # noqa: E402
from hotline_percept import (SendPublicMessage, SendPrivateMessage,  # noqa: E402
                             HotlinePrivateROMANCERMessage)
from hotline_rules import DeterrentThreat  # noqa: E402

print(f'ROMANCER copy: {ROOT}')
sup = SingleThreadSupervisor()
env = SingleThreadEnvironment(sup, None, None)

# ---- Defect 4: with default settings, emotion can never take control ----
a = Amygdala(env, 0.0, initial_freeze=0.8)
print(f'[4] defaults: P0={a.pbf}, H={a.pbf_halflife}, Pmax={a.max_pbf}, theta={a.response_threshhold}')
seen = set()
peak = 0.0
for _ in range(96):
    a.update_parameters(UpdateAmygdalaParameters(delta_pbf=0.5, delta_fight=0.0, delta_flight=0.0, delta_freeze=0.0))
    p = a.current_amygdala_parameters()
    peak = max(peak, p.current_pbf)
    seen.add(p.current_dominant_response)
print(f'[4] after 96 stimuli of +0.5: max P = {peak:.4f}; dominant responses seen = {seen}')
print('    (the code needs P > theta, but P can never exceed Pmax = theta = 1.0;'
      ' this default is left as it is: RAND\'s experiments set theta below 1)')

# ---- Defect 6: Peace (rung 0) and the -1 index in the case-based reasoner ----
LADDER = ['Peace', 'Agitation', 'Bellicosity', 'Hot War', 'Nuclear War']


class _Rung:
    def __init__(self, name):
        self.name = name


class _Ladder:
    """Stands in for the parent reasoner: only its five-rung ladder is used."""
    escalation_ladder = [_Rung(n) for n in LADDER]


class _Mop:
    """Just enough of a MOP for decide_next_rung: the current case and one precedent."""

    def __init__(self, current_rung, old_current, old_next):
        self.slots = {'percepts': None, 'current_rung': current_rung}
        self.absts = set()
        self._old = type('Old', (), {'slots': {'current_rung': old_current, 'next_rung': old_next,
                                                'percepts': None, 'outcome': None},
                                     'get_filler': lambda s, k: s.slots[k], 'mop_name': 'precedent'})()

    def get_filler(self, key):
        return self._old if key == 'old' else self.slots[key]


class _Distance:
    def __init__(self, d):
        self.d = d

    def compare_two_percept_groups(self, a, b):
        return self.d


cbr = EscalationLadderCBR(env, 0.0, comparer_sorter=HLRComparerSorter(), parent_elr=_Ladder())
cbr.mop_comparer_sorter = _Distance(300)  # "somewhat distant": move one step toward the precedent
nxt = cbr.decide_next_rung(None, _Mop(current_rung=0, old_current=3, old_next=1))
print(f'[6] at Peace, precedent 3 -> 1, moderate distance: next rung = {nxt} -> ladder[{nxt}] = {LADDER[nxt]!r}')
slots = cbr.make_scenario_slots([], current_rung=1, next_rung=0)
print(f"[6] a 1 -> 0 de-escalation keeps next_rung in its slots? {'next_rung' in slots}")

# ---- Defect 10: messages with a deadline, and private messages ----
dt = DeterrentThreat(provocation=25, threat=26, deadline=1000.0, actionlexicon=None)
try:
    m = SendPublicMessage(dt).coerce_to_message(uid=1, time=500.0, sender=(2, 7), recipient=(1, 1))
    print(f'[10] public message with deadline: ok, deadline = {m.submessage.deadline}')
except Exception as e:  # the original fails here
    print(f'[10] public message with deadline: {type(e).__name__}: {e}')
m = SendPrivateMessage(DeterrentThreat(25, 26, None, None)).coerce_to_message(
    uid=2, time=500.0, sender=(2, 7), recipient=(1, 1), addressee=8)
kind = 'private' if isinstance(m, HotlinePrivateROMANCERMessage) else 'PUBLIC'
print(f'[10] private message is delivered as {type(m).__name__} ({kind})')
