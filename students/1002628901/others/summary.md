# Results summary

Same settings as the report: Blue θ = 0.2, Red θ = 0.7, supervisor seed 12345, one day (86,400 s).

## 1. Original vs fixed code (normal perception)

| Measure | Original | Fixed |
| --- | --- | --- |
| Blue first escalation (Agitation) | 6,859.6 s | 5,859.6 s |
| Red first escalation (Agitation) | 8,859.6 s | 7,859.6 s |
| Blue reaches Bellicosity | 46,859.6 s | 39,459.6 s |
| Red reaches Bellicosity | 26,859.6 s | 25,859.6 s |
| Highest rung (Blue / Red) | Bellicosity / Bellicosity | Bellicosity / Bellicosity |
| R̂ path (Blue) | 0.5 → 0.8 → 0.5 → 0.0 | 0.5 → 0.8 → 1.0 |
| Items carried out (Blue / Red) | 14 / 10 | 15 / 10 |

## 2. Misperception experiment (Blue θ = 0.2)

| Measure | Normal (fixed) | Misperception (fixed) | Stress bias (fixed) | Misperception (original) |
| --- | --- | --- | --- | --- |
| Red actions Blue misread | 0 | 7 | 7 | 6 |
| Blue highest rung | Bellicosity (39,459.6 s) | Nuclear War (79,104.6 s) | Nuclear War (79,104.6 s) | Nuclear War (66,859.6 s) |
| Blue reaches Hot War | - | 59,104.6 s | 59,104.6 s | 46,859.6 s |
| Red highest rung | Bellicosity (25,859.6 s) | Nuclear War (63,104.6 s) | Nuclear War (63,104.6 s) | Hot War (48,859.6 s) |
| Last R̂ (Red) | 1.0 | 1.0 | 1.0 | 0.0 |
| Items carried out (Blue / Red) | 15 / 10 | 24 / 16 | 24 / 16 | 16 / 15 |

## 3. Sensitivity to Blue θ (fixed code)

| Blue θ | Normal | Misperception | Stress bias |
| --- | --- | --- | --- |
| 0.25 | Blue Bellicosity, Red Bellicosity (last: Blue Bellicosity; misread 0) | Blue Nuclear War, Red Nuclear War (last: Blue Hot War; misread 7) | Blue Nuclear War, Red Nuclear War (last: Blue Hot War; misread 7) |
| 0.3 | Blue Bellicosity, Red Bellicosity (last: Blue Bellicosity; misread 0) | Blue Nuclear War, Red Nuclear War (last: Blue Hot War; misread 7) | Blue Nuclear War, Red Nuclear War (last: Blue Hot War; misread 6) |

"Items carried out" counts every entry in the reasoner's actions_taken list: actions, messages, rung changes, and re-deliberations.
