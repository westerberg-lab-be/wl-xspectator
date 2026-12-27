# How long each function's mutation takes (2026-12-27)

What `tools/mutation_gate.py --by-time` cuts the full check's ten parts by. **Made by** `tools/sweep_weights.py` from the logs of two full checks on
GitHub's runners (ubuntu-24.04): run 51927775172 (commit 44b686c, all ten parts) and run 51965434151 (commit adcc3b9; part 3 was stopped at its 180 minutes
after its last function, so its times are divided by the median of the other parts). A weight is a function's seconds over the seconds that one run of the
whole suite took on the same machine.

- Cut by count, the parts took from 11 to 154 minutes of mutation in the second run. Cut by these weights, they hold 3.2 to 4.0 suite runs each (COMPUTED; the
  next full check measures it).
- A function with no weight counts as its module's median. Make the weights anew, in a folder with the new date, when the parts drift apart again.
- `observations.tsv` holds every time, `weights.json` each function's mean.
