"""Turn the result.json files written by exp_runner.py into the tables of report ch. 7.

Usage:  python summarize.py <results folder>     (writes <results folder>/summary.md)
"""
import json
import pathlib
import sys

if len(sys.argv) != 2:
    sys.exit(__doc__)
RES = pathlib.Path(sys.argv[1])


def load(name):
    p = RES / f'{name}.json'
    return json.loads(p.read_text(encoding='utf-8'))['summary'] if p.exists() else None


def t(x):
    return f'{x:,.1f} s' if x is not None else '-'


def first(s, who, rung):
    return s[who]['first_reached'].get(rung)


def path(s, who):
    return ' → '.join(f'{v:.1f}' for v in s[who]['R_hat_path'])


lines = ['# Results summary', '',
         'Same settings as the report: Blue θ = 0.2, Red θ = 0.7, supervisor seed 12345, one day (86,400 s).', '']

o, f = load('original_standard'), load('fixed_standard')
if o and f:
    lines += ['## 1. Original vs fixed code (normal perception)', '',
              '| Measure | Original | Fixed |', '| --- | --- | --- |',
              f"| Blue first escalation (Agitation) | {t(first(o,'Blue','Agitation'))} | {t(first(f,'Blue','Agitation'))} |",
              f"| Red first escalation (Agitation) | {t(first(o,'Red','Agitation'))} | {t(first(f,'Red','Agitation'))} |",
              f"| Blue reaches Bellicosity | {t(first(o,'Blue','Bellicosity'))} | {t(first(f,'Blue','Bellicosity'))} |",
              f"| Red reaches Bellicosity | {t(first(o,'Red','Bellicosity'))} | {t(first(f,'Red','Bellicosity'))} |",
              f"| Highest rung (Blue / Red) | {o['Blue']['highest_rung']} / {o['Red']['highest_rung']} | {f['Blue']['highest_rung']} / {f['Red']['highest_rung']} |",
              f"| R̂ path (Blue) | {path(o,'Blue')} | {path(f,'Blue')} |",
              f"| Items carried out (Blue / Red) | {o['Blue']['actions_taken']} / {o['Red']['actions_taken']} | {f['Blue']['actions_taken']} / {f['Red']['actions_taken']} |",
              '']

cols = [('Normal (fixed)', 'fixed_standard'), ('Misperception (fixed)', 'fixed_misperceive_blue'),
        ('Stress bias (fixed)', 'fixed_stress_bias'), ('Misperception (original)', 'original_misperceive_blue')]
data = [(c, load(n)) for c, n in cols]
data = [(c, s) for c, s in data if s]
if data:
    def rung_at(s, who):
        top = s[who]['highest_rung']
        tt = s[who]['first_reached'].get(top)
        return f'{top} ({t(tt)})' if tt is not None else top
    lines += ['## 2. Misperception experiment (Blue θ = 0.2)', '',
              '| Measure | ' + ' | '.join(c for c, _ in data) + ' |',
              '| --- |' + ' --- |' * len(data),
              '| Red actions Blue misread | ' + ' | '.join(str(s['Blue']['misreadings']) for _, s in data) + ' |',
              '| Blue highest rung | ' + ' | '.join(rung_at(s, 'Blue') for _, s in data) + ' |',
              '| Blue reaches Hot War | ' + ' | '.join(t(first(s, 'Blue', 'Hot War')) for _, s in data) + ' |',
              '| Red highest rung | ' + ' | '.join(rung_at(s, 'Red') for _, s in data) + ' |',
              '| Last R̂ (Red) | ' + ' | '.join(f"{s['Red']['R_hat_path'][-1]:.1f}" for _, s in data) + ' |',
              '| Items carried out (Blue / Red) | ' + ' | '.join(f"{s['Blue']['actions_taken']} / {s['Red']['actions_taken']}" for _, s in data) + ' |',
              '']

rows = []
for th in ('0.25', '0.3'):
    cells = []
    for n in ('standard', 'misperceive_blue', 'stress_bias'):
        s = load(f'fixed_{n}_theta{th}')
        if not s:
            cells.append('-')
            continue
        cells.append(f"Blue {s['Blue']['highest_rung']}, Red {s['Red']['highest_rung']}"
                     f" (last: Blue {s['Blue']['last_rung']}; misread {s['Blue']['misreadings']})")
    rows.append(f'| {th} | ' + ' | '.join(cells) + ' |')
if any('-' != c for r in rows for c in r.split(' | ')[1:]):
    lines += ['## 3. Sensitivity to Blue θ (fixed code)', '',
              '| Blue θ | Normal | Misperception | Stress bias |', '| --- | --- | --- | --- |'] + rows + ['']

lines += ['"Items carried out" counts every entry in the reasoner\'s actions_taken list:'
          ' actions, messages, rung changes, and re-deliberations.', '']
out = RES / 'summary.md'
out.write_text('\n'.join(lines), encoding='utf-8')
print(out.read_text(encoding='utf-8'))
