"""Defect 4 (default amygdala never dominates) and defect 10 (message coercion) checks.
usage: python unit_checks.py <copied hotline demo dir>"""
import os, sys
here = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, here)
import romancer_alias; romancer_alias.install()
d = sys.argv[1]; os.chdir(d); sys.path.insert(0, d)
from romancer.agent.amygdala import Amygdala, UpdateAmygdalaParameters
from romancer.supervisor.singlethreadsupervisor import SingleThreadSupervisor
from romancer.environment.singlethreadenvironment import SingleThreadEnvironment

sup = SingleThreadSupervisor(); env = SingleThreadEnvironment(sup, None, None); sup.environment = env
a = Amygdala(environment=env, time=0.0)          # every parameter at its default (amygdala.py:35)
print(f"[4] defaults: P0={a.pbf}, H={a.pbf_halflife}, Pmax={a.max_pbf}, theta={a.response_threshhold}")
seen = set(); maxp = 0.0
for k in range(1, 97):                            # one stimulus every 900 s for a day, each +0.5 PBF and +1 fight
    t = 900.0 * k
    a.forward_simulation(t)
    a.update_parameters(UpdateAmygdalaParameters(0.5, 1.0, 0.0, 0.0))
    s = a.current_amygdala_parameters()
    seen.add(s.current_dominant_response); maxp = max(maxp, s.current_pbf)
print(f"[4] after 96 stimuli of +0.5: max P = {maxp:.4f}; dominant responses seen = {seen}")

from hotline_percept import SendPublicMessage, SendPrivateMessage
from hotline_rules import DeterrentThreat, load_ladder_inputs
lex = load_ladder_inputs('data/ladder.csv', {"Self": "Blue", "Adversary": "Red"})[0]
dt = DeterrentThreat(25, 26, 3600.0, lex)       # a deterrent threat with a deadline
try:
    SendPublicMessage(dt).coerce_to_message(uid=1, time=100.0, sender=(2, 10), recipient=(1, 1))
    print("[10] public message with deadline: ok")
except Exception as e:
    print(f"[10] public message with deadline -> {type(e).__name__}: {e}")
m = SendPrivateMessage(DeterrentThreat(25, 26, None, lex)).coerce_to_message(uid=2, time=100.0, sender=(2, 10), recipient=(1, 1))
print(f"[10] private message is delivered as {type(m).__name__}")
