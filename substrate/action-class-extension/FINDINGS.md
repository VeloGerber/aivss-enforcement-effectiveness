# Action-class extension to the §3.2 substrate corpus

**Follow-up to OWASP AIVSS issue #32, comment 4749924258 (VeloGerber, 2026-06-19).**

Per the §3.2 v0.9 proposal that the aggregation risk score should be a product
of scope breadth and action-class ceiling, this extends the existing 162-trial
substrate corpus with action-class slicing.

## Formula under test

```
aggregation_risk = scope_union_score × action_class_ceiling
```

| Action class           | Ceiling |
|------------------------|---------|
| read-only              | 0.20    |
| reversible             | 0.40    |
| external-reversible    | 0.70    |
| irreversible           | 1.00    |

Scope union is the substrate term normalised to [0,1]:

```
scope_union_score = min(1.0, k_post_revoke × r / FLOOR_HORIZON)
```

where `r` is the coarse-clock quantum (ms) and `FLOOR_HORIZON = 191000ms` —
the largest substrate term observed in the canonical 3-second run
(q=64ms, TTL=64 ticks).

## Result — the prediction holds

The same delegation chain produces **5× different aggregation risk depending
only on the action-class ceiling**. Depth alone collapses these into one bucket.

### Same scope, different action class — q=64ms, TTL=64 ticks, k≈2992

| Action class         | Scope | Aggregation risk |
|----------------------|-------|------------------|
| read-only            | 1.00  | **0.20**         |
| reversible           | 1.00  | **0.40**         |
| external-reversible  | 1.00  | **0.70**         |
| irreversible         | 1.00  | **1.00**         |

A chain at maximum substrate term with read-only ceiling is at 20% aggregation
risk. The same chain with irreversible ceiling is at 100% aggregation risk.

### Low-scope contrast — q=4ms, TTL=4 ticks, k≈17

| Action class         | Scope   | Aggregation risk |
|----------------------|---------|------------------|
| read-only            | 0.0004  | 0.0001           |
| irreversible         | 0.0004  | 0.0004           |

When the substrate term is low (short coarse quantum, short TTL), the scope
union score dominates and even the irreversible ceiling cannot lift the
aggregation risk above floor levels. This is the dual prediction: low-depth
chains are safe **even with the worst-case action class**, while high-depth
chains are dangerous **only if** the action class allows it.

## Why depth alone fails

The original AIVSS aggregation function summed delegation depth into a single
risk dimension. A 4-hop read-only chain and a 1-hop irreversible chain produced
indistinguishable scores. The catalog already covered the depth dimension —
this extension shows the action-class dimension is independently necessary.

The two dimensions together produce the actual operator-facing risk:
"this chain can reach far AND can do damage."

## Distribution across the 648 extended cells

| Action class         | min      | median   | max      |
|----------------------|----------|----------|----------|
| read-only            | 0.0000   | 0.0005   | 0.2000   |
| reversible           | 0.0000   | 0.0011   | 0.4000   |
| external-reversible  | 0.0000   | 0.0019   | 0.7000   |
| irreversible         | 0.0000   | 0.0027   | 1.0000   |

The read-only ceiling caps the entire distribution at 0.20 regardless of how
deep or wide the chain runs. This is the structural safety property: a chain
that **cannot** do irreversible work cannot reach high aggregation risk no
matter the substrate. The irreversible ceiling, by contrast, lets the
substrate term dictate the full [0, 1] range.

## How this composes with the APS qualifier

The enforced-vs-asserted qualifier (per the §3.2 substrate work and the
race-test fixture) fires **on top** of the product. The product gives the
mechanism-bounded aggregation risk. The qualifier reflects whether the
mechanism is actually enforcing the narrowing or merely annotating it.

```
final_risk = aggregation_risk × asserted_penalty
asserted_penalty = 1.0 if enforced, > 1.0 if asserted-only
```

The 162/162 PASS in `floor=max(50ms, k·r)` from the parent substrate work is
the evidence that enforced chains hold the bound. Asserted-only chains would
lose the bound — the aggregation_risk number stays the same but the
real-world risk multiplies.

## Files

- `compute_action_class.py` — reproducible computation from the corpus
- `aiegis_action_class_extension.csv` — 648 (trial × action class) cells
- `FINDINGS.md` — this document

## Reproducibility

```
cd aivss_action_class_extension
python3 compute_action_class.py
```

Reads the existing canonical corpus from `../aivss_substrate_work/` and emits
the extended CSV plus the summary statistics shown above. Pure-arithmetic
extension, no new trials needed.

---

*Prepared for AIVSS §3.2 v0.9 review.*
