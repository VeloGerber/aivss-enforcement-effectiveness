#!/usr/bin/env python3
"""
Action-class extension to the §3.2 substrate corpus.

Per OWASP AIVSS issue #32, comment 4749924258 (VeloGerber 2026-06-19), this slices
the existing 162-trial substrate corpus by the action-class of what each hop is
authorised to perform, and computes the proposed aggregation_risk formula:

    aggregation_risk = scope_union_score × action_class_ceiling

Action-class ceilings (per the comment thread):
    read-only           0.2
    reversible          0.4
    external-reversible 0.7
    irreversible        1.0

Scope union score (depth-equivalent normaliser, from §3.2 substrate term):
    scope_union_score = min(1.0, k_post_revoke × r / FLOOR_HORIZON)
    where r = quantum (ms), and FLOOR_HORIZON = 191000 ms (191s, the max observed
    substrate term in the canonical 3-second run on q=64/TTL=64).

This gives a dimensionless [0, 1] product across the matrix. The key prediction
to verify: chains with read-only ceilings absorb the substrate term (low product
even at high depth/scope); chains with one irreversible hop ride the ceiling to
maximum risk regardless of depth (high product even at low depth/scope).

Outputs:
    aiegis_action_class_extension.csv  — every original trial × 4 action classes
    findings.md                         — analysis + key cells
"""
import csv
import statistics
from pathlib import Path

HERE = Path(__file__).parent
SOURCE_DIR = HERE.parent / "aivss_substrate_work"

ACTION_CLASSES = [
    ("read_only",            0.2),
    ("reversible",           0.4),
    ("external_reversible",  0.7),
    ("irreversible",         1.0),
]

FLOOR_HORIZON_MS = 191_000.0  # max substrate term in canonical 3s run

def scope_union_score(k_post_revoke: int, quantum_ms: int) -> float:
    """Normalise the substrate term k×r into a [0,1] scope union score.
    Captures how much of the contractual floor horizon the chain consumes."""
    substrate_term = k_post_revoke * quantum_ms
    return min(1.0, substrate_term / FLOOR_HORIZON_MS)

def load_trials() -> list[dict]:
    """Pull the 162 canonical trials + 12 stress trials."""
    rows = []
    for name, host in [("aiegis_sweep.csv", "vps"),
                       ("aiegis_sweep_mac.csv", "mac"),
                       ("aiegis_stress.csv", "vps_stress")]:
        path = SOURCE_DIR / name
        if not path.exists():
            continue
        with open(path) as f:
            r = csv.DictReader(f)
            for row in r:
                row["_host"] = host
                row["quantum_ms"]   = int(float(row["quantum_ms"]))
                row["ttl_ticks"]    = int(float(row["ttl_ticks"]))
                row["trial"]        = int(float(row["trial"]))
                row["k_post_revoke"] = int(float(row["k_post_revoke"]))
                row["worst_lag_ms"]  = float(row["worst_lag_ms"])
                row["floor_ms"]      = float(row["floor_ms"])
                rows.append(row)
    return rows

def main():
    trials = load_trials()
    print(f"loaded {len(trials)} trials")

    # Compute the product across every (trial, action_class) cell
    out_rows = []
    for t in trials:
        scope = scope_union_score(t["k_post_revoke"], t["quantum_ms"])
        for ac_name, ac_ceiling in ACTION_CLASSES:
            aggregation_risk = scope * ac_ceiling
            out_rows.append({
                "host":              t["_host"],
                "quantum_ms":        t["quantum_ms"],
                "ttl_ticks":         t["ttl_ticks"],
                "trial":             t["trial"],
                "k_post_revoke":     t["k_post_revoke"],
                "worst_lag_ms":      t["worst_lag_ms"],
                "floor_ms":          t["floor_ms"],
                "action_class":      ac_name,
                "action_class_ceiling": ac_ceiling,
                "scope_union_score": round(scope, 4),
                "aggregation_risk":  round(aggregation_risk, 4),
            })

    # Write extended CSV
    out_csv = HERE / "aiegis_action_class_extension.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader()
        for r in out_rows: w.writerow(r)
    print(f"wrote {out_csv} ({len(out_rows)} cells)")

    # Key analysis: confirm the prediction
    # All-read-only chains at MAX scope vs single-irreversible chains at MIN scope
    by_class = {ac[0]: [] for ac in ACTION_CLASSES}
    for r in out_rows:
        by_class[r["action_class"]].append(r["aggregation_risk"])

    print("\n=== aggregation_risk distribution by action class ===")
    for ac_name, _ in ACTION_CLASSES:
        v = by_class[ac_name]
        print(f"  {ac_name:>22} | min={min(v):.4f}  med={statistics.median(v):.4f}  max={max(v):.4f}")

    # Find the predictive cells: same depth, different ceilings
    # Take a high-depth cell (q=64, ttl=64) and show the spread
    print("\n=== key prediction cell · q=64ms, ttl=64 ticks (highest substrate term) ===")
    high_k = [r for r in out_rows if r["quantum_ms"] == 64 and r["ttl_ticks"] == 64 and r["trial"] == 1 and r["host"] == "vps"]
    if not high_k:
        # Fallback to mac
        high_k = [r for r in out_rows if r["quantum_ms"] == 64 and r["ttl_ticks"] == 64 and r["trial"] == 1]
    for r in high_k:
        print(f"  ac={r['action_class']:<22} scope={r['scope_union_score']:.4f}  agg_risk={r['aggregation_risk']:.4f}")

    # And the prediction: low-depth (q=4 ttl=4) with irreversible ceiling
    print("\n=== contrast cell · q=4ms, ttl=4 ticks (low substrate term) ===")
    low_k = [r for r in out_rows if r["quantum_ms"] == 4 and r["ttl_ticks"] == 4 and r["trial"] == 1 and r["host"] == "vps"]
    for r in low_k:
        print(f"  ac={r['action_class']:<22} scope={r['scope_union_score']:.4f}  agg_risk={r['aggregation_risk']:.4f}")

if __name__ == "__main__":
    main()
