# C4 Phase 1 — Arabian Sea Diagnosis

## Finding

The weakness is principally **near-mask confinement plus a relative-threshold effect**, not proof that wind energy should be forced to persist.

The official Arabian propagation gate requires both late outside-near energy to exceed 1.5 times Day-1 outside-near energy and to exceed 2% of maximum total energy. C3-A has 55/718 passes, but 718/718 localized, non-teleporting and physical-valid trajectories. The second condition is the dominant bottleneck: its denominator includes the large immediate local wind response. Raising the Day-1 response would therefore not be a valid remedy.

| C3-A validation property | Evidence |
| --- | --- |
| forecast points / mean skill | 9.6354 / +0.037973 |
| Arabian / Bay propagation | 55/718 / 707/718 |
| exact null difference | 0.0 |
| day-8 tp / t2m variance ratio | 0.4992 / 0.9862 |

V4-D/V4-D.1 show declining wind energy but smaller later pressure, TCWV, rainfall, and temperature differences. This is weak cross-variable coupling, not complete trajectory collapse. The thermodynamic Bay response has different dynamics and cannot validate an Arabian wind-persistence target.

## Required refresh before C4

Regenerate, on the current revision and using the unchanged official helpers, lead/channel total, near, reachable-outside-near, and far energy; condition-1 / condition-2 failures; response centroid/radius; wind direction/magnitude; and pre-intervention regime summaries. Report year and season blocks as well as raw overlapping-window counts. Use only train data for any later objective design.

## C4 implication

The defensible hypothesis is that ordinary transition training lacks diverse, paired response trajectories. It does not justify a target for fixed energy, fixed radius, or the Arabian mask. C4-A must preserve the ordinary forecast objective and earn any further dynamics regularization with evidence.

