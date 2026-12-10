"""Run one ROMANCER hotline-demo day and record what happened.

Usage:
    python exp_runner.py <ROMANCER copy> <setting> <result.json> [run_hotline arguments]

<ROMANCER copy>  a copy of RAND ROMANCER (commit 8c939e2), original or with the fixes applied
<setting>        standard          the shipped perception filter (no misreading)
                 misperceive_blue  Blue always reads Red's threat k as threat k+1
                 stress_bias       both sides read the other's threat one level higher,
                                   but only while their own amygdala is dominant
[arguments]      e.g. blue_response_threshhold=0.25   (or a JSON object)

The demo code is not edited. The script only (1) replaces the place where the demo builds
its perception filters and (2) wraps three reasoner methods to record rung changes, the
resolve estimate R_hat, and the actions taken. Plots are saved next to result.json.
"""
import contextlib
import importlib
import importlib.abc
import importlib.util
import io
import json
import os
import pathlib
import sys

if len(sys.argv) < 4:
    sys.exit(__doc__)
ROOT = pathlib.Path(sys.argv[1]).resolve()
SETTING = sys.argv[2]
OUT = pathlib.Path(sys.argv[3]).resolve()
KWARGS = {}
for arg in sys.argv[4:]:  # either a JSON object or key=value pairs, e.g. blue_response_threshhold=0.25
    if arg.lstrip().startswith('{'):
        KWARGS.update(json.loads(arg))
    else:
        key, value = arg.split('=', 1)
        KWARGS[key] = json.loads(value)
assert SETTING in ('standard', 'misperceive_blue', 'stress_bias'), SETTING
DEMO = ROOT / 'demo' / 'hotline'
OUT.parent.mkdir(parents=True, exist_ok=True)

# Load the romancer and casebasedreasoner packages of this copy, ahead of any installed ones.
sys.path[:0] = [str(DEMO), str(ROOT / 'romancer'), str(ROOT / 'casebasedreasoner')]


class _Alias(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """The original code imports 'romancer.romancer.X' (defect 1). Map it to 'romancer.X'
    so the original can run at all. The fixed copy never uses this."""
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
import matplotlib.pyplot as plt  # noqa: E402

plt.show = lambda *a, **k: None
_savefig = plt.savefig
PLOTS = OUT.parent / (OUT.stem + '_plots')


def _save(fname, *a, **k):
    PLOTS.mkdir(exist_ok=True)
    return _savefig(PLOTS / pathlib.Path(str(fname)).name, *a, **k)


plt.savefig = _save
os.chdir(DEMO)  # the demo reads data/ladder.csv relative to its own folder

import romancer  # noqa: E402
import casebasedreasoner  # noqa: E402
import hotline_demo  # noqa: E402
import hotline_reasoner  # noqa: E402
from hotline_percept import HotlinePerceptionFilter, HotlineActionPercept  # noqa: E402
from casebasedreasoner.escalationladderreasoner import EscalationLadderCBR  # noqa: E402
from casebasedreasoner.MOP_comparer_sorter import HLRComparerSorter  # noqa: E402
from romancer.supervisor.singlethreadsupervisor import SingleThreadSupervisor  # noqa: E402
from romancer.environment.singlethreadenvironment import SingleThreadEnvironment  # noqa: E402

for mod in (romancer, casebasedreasoner, hotline_demo):  # prove which copy is running
    assert str(ROOT) in str(pathlib.Path(mod.__file__).resolve()), (mod.__name__, mod.__file__)

log = {'setting': SETTING, 'kwargs': KWARGS, 'root': str(ROOT),
       'rung_changes': [], 'resolve': [], 'actions': []}
KNOWN = {i for i in range(61)}


class ReadingFilter(HotlinePerceptionFilter):
    """Keep the real action; change only the action this agent perceives, using a reading table."""

    def __init__(self, agent, table, only_when_stressed):
        super().__init__(agent=agent, known=KNOWN, substitutions={}, wildcard=-1)
        self.table = table
        self.only_when_stressed = only_when_stressed
        self.translated = 0

    def digest_percept(self, percept):
        params = self.agent.amygdala.current_amygdala_parameters()
        stressed = params.current_dominant_response is not None
        active = (not self.only_when_stressed) or stressed
        self.substitutions = self.table if active else {}
        if isinstance(percept, HotlineActionPercept) and percept.action_taken in self.substitutions:
            self.translated += 1  # one misreading
            percept = HotlineActionPercept(actor=percept.actor,
                                           action_taken=self.substitutions[percept.action_taken])
        return super().digest_percept(percept)  # messages use the same table (when translation is on)


def up_one(side):
    """Read the side's threat k as threat k+1. Threat k is action 6(k-1)+1 for Red, 6(k-1)+2 for Blue."""
    base = 1 if side == 'Red' else 2
    return {6 * (k - 1) + base: 6 * k + base for k in range(1, 10)}


made = []


def filter_factory(agent=None, known=None, substitutions=None, wildcard=-1):
    side = 'Red' if not made else 'Blue'  # run_hotline builds Red's filter first
    adversary = 'Blue' if side == 'Red' else 'Red'
    if SETTING == 'standard':
        f = HotlinePerceptionFilter(agent=agent, known=known, substitutions=substitutions, wildcard=wildcard)
        f.translated = 0
    elif SETTING == 'misperceive_blue':
        f = ReadingFilter(agent, up_one(adversary) if side == 'Blue' else {}, only_when_stressed=False)
    else:  # stress_bias
        f = ReadingFilter(agent, up_one(adversary), only_when_stressed=True)
    f.side = side
    made.append(f)
    return f


hotline_demo.HotlinePerceptionFilter = filter_factory

R = hotline_reasoner.HotlineLadderReasoner
_push, _upd, _take = R._push_rung_change_action, R.update_resolve, R.take_next_action


def push(self, current_rung, next_rung, why=''):
    lad = self.escalation_ladder
    log['rung_changes'].append({'t': round(self.environment.time, 1), 'who': self.identity,
                                'from': lad.rung_number(current_rung), 'to': lad.rung_number(next_rung),
                                'why': why})
    return _push(self, current_rung, next_rung, why)


def upd(self):
    r = _upd(self)
    log['resolve'].append({'t': round(self.time, 1), 'who': self.identity,
                           'R_hat': round(self.perceived_adversary_resolve, 4)})
    return r


def take(self):
    # every item the reasoner carries out is appended to its actions_taken list:
    # actions, messages, rung changes, and re-deliberations
    t, action, _ = self.planned_actions[0]
    kind = type(action).__name__
    if getattr(action, 'action_id', 0) == -1:
        kind = 'Redeliberate'
    log['actions'].append({'t': round(t, 1), 'who': self.identity, 'kind': kind,
                           'what': repr(getattr(action, 'submessage', getattr(action, 'action_id', '')))})
    return _take(self)


R._push_rung_change_action, R.update_resolve, R.take_next_action = push, upd, take

# Same start as the demo's __main__: two case-based reasoners in training mode.
sup = SingleThreadSupervisor()
env = SingleThreadEnvironment(sup, None, None)
blue_elcbr = EscalationLadderCBR(env, 0.0, comparer_sorter=HLRComparerSorter())
env = SingleThreadEnvironment(sup, None, None)
red_elcbr = EscalationLadderCBR(env, 0.0, comparer_sorter=HLRComparerSorter())
args = dict(blue_elcbr=blue_elcbr, red_elcbr=red_elcbr, blue_train_elcbr=True, red_train_elcbr=True)
args.update(KWARGS)

buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    hotline_demo.run_hotline(**args)
(OUT.parent / (OUT.stem + '_log.txt')).write_text(buf.getvalue(), encoding='utf-8')

RUNGS = ['Peace', 'Agitation', 'Bellicosity', 'Hot War', 'Nuclear War']
summary = {}
for who in ('Blue', 'Red'):
    ch = [c for c in log['rung_changes'] if c['who'] == who]
    first = {}
    for c in ch:
        if c['to'] > c['from']:
            first.setdefault(RUNGS[c['to']], c['t'])
    path = [0.5]
    for r in log['resolve']:
        if r['who'] == who and r['R_hat'] != path[-1]:
            path.append(r['R_hat'])
    reached = max([0] + [c['to'] for c in ch])
    summary[who] = {'first_reached': first,
                    'highest_rung': RUNGS[reached],
                    'last_rung': RUNGS[ch[-1]['to']] if ch else 'Peace',
                    'R_hat_path': path,
                    'actions_taken': sum(1 for a in log['actions'] if a['who'] == who),
                    'actions_and_messages': sum(1 for a in log['actions'] if a['who'] == who and
                                                a['kind'] not in ('HotlineRungChangeMessage', 'Redeliberate')),
                    'misreadings': next(f.translated for f in made if f.side == who)}
log['summary'] = summary
OUT.write_text(json.dumps(log, indent=1, ensure_ascii=False), encoding='utf-8')
print(json.dumps(summary, indent=1))
