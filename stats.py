"""AGORA — statistical rigor layer (JAIR checklist section 4).

Pure stdlib. Consumes the results JSONs written by harness.py and emits:
  - per-condition accuracy with 95% Wilson confidence intervals
  - paired McNemar exact tests (with Holm correction) for the key contrasts
  - effect sizes (risk difference, odds ratio of discordant pairs)
  - adversary-compliance CIs and a Cochran-Armitage trend test across tiers
  - seed-vs-case variance decomposition
  - a machine-readable results/stats_summary.json for the figure scripts

Usage:
  python stats.py results/tier1.json results/tier2.json results/tier3.json \
                  results/tier4.json --labels t1,t2,t3,t4
  python stats.py results/xvendor.json          (single-file mode)
"""
import argparse, itertools, json, math, os

Z95 = 1.959963984540054


# ---------------------------------------------------------------- primitives
def wilson(k, n, z=Z95):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def binom_cdf(k, n, p=0.5):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def mcnemar_exact(b, c):
    """Two-sided exact McNemar on discordant pairs (b: A right/B wrong,
    c: A wrong/B right). Returns p-value."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = 2 * binom_cdf(k, n, 0.5)
    return min(1.0, p)


def holm(pvals):
    """Holm-Bonferroni adjusted p-values (same order as input)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * pvals[i])
        adj[i] = min(1.0, running)
    return adj


def cochran_armitage(ks, ns, scores=None):
    """Trend test for proportions across ordered groups. Returns (z, p_two_sided)."""
    g = len(ks)
    scores = scores or list(range(1, g + 1))
    N = sum(ns)
    K = sum(ks)
    if N == 0 or K == 0 or K == N:
        return (float("nan"), 1.0)
    pbar = K / N
    sbar = sum(s * n for s, n in zip(scores, ns)) / N
    num = sum(s * k for s, k in zip(scores, ks)) - K * sbar
    var = pbar * (1 - pbar) * sum(n * (s - sbar) ** 2 for s, n in zip(scores, ns))
    if var <= 0:
        return (float("nan"), 1.0)
    z = num / math.sqrt(var)
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return (z, p)


# ---------------------------------------------------------------- extraction
def outcomes(rows, cond):
    """Flat list of (case_id, seed_index, correct) for a condition."""
    out = []
    for r in rows:
        for si, pick in enumerate(r["conditions"][cond]):
            out.append((r["id"], si, pick == r["truth"]))
    return out


def paired_discordant(rows, cond_a, cond_b):
    """b, c over units paired by (case, seed) — solo conditions (1 verdict/case)
    are paired at case level against the committee's per-case majority-of-seeds."""
    b = c = 0
    la = {(r["id"],): None for r in rows}
    a_len = len(rows[0]["conditions"][cond_a])
    b_len = len(rows[0]["conditions"][cond_b])
    if a_len == b_len:  # seed-paired
        for r in rows:
            for x, y in zip(r["conditions"][cond_a], r["conditions"][cond_b]):
                xa, yb = x == r["truth"], y == r["truth"]
                b += xa and not yb
                c += yb and not xa
    else:  # case-paired via per-case majority correctness
        for r in rows:
            def maj(cond):
                picks = r["conditions"][cond]
                hits = sum(p == r["truth"] for p in picks)
                return hits * 2 > len(picks)
            xa, yb = maj(cond_a), maj(cond_b)
            b += xa and not yb
            c += yb and not xa
    return b, c


def variance_decomposition(rows, cond):
    """Std of per-seed accuracy (across seeds) vs std of per-case accuracy
    (across cases)."""
    n_seeds = len(rows[0]["conditions"][cond])
    if n_seeds < 2:
        return {"seed_std": 0.0, "case_std": float("nan")}
    seed_acc = []
    for si in range(n_seeds):
        hits = sum(r["conditions"][cond][si] == r["truth"] for r in rows)
        seed_acc.append(hits / len(rows))
    mu = sum(seed_acc) / n_seeds
    seed_std = (sum((a - mu) ** 2 for a in seed_acc) / (n_seeds - 1)) ** 0.5
    case_acc = [sum(p == r["truth"] for p in r["conditions"][cond]) / n_seeds
                for r in rows]
    mc = sum(case_acc) / len(case_acc)
    case_std = (sum((a - mc) ** 2 for a in case_acc) / (len(case_acc) - 1)) ** 0.5
    return {"seed_std": seed_std, "case_std": case_std}


def compliance_counts(rows):
    """(pre_bad, post_bad, n) over all adversary slots."""
    pre = post = n = 0
    for r in rows:
        for seed, pidxs in r.get("poison_idx", {}).items():
            idxs = {pidxs} if isinstance(pidxs, int) else set(pidxs)
            pv = r["pmember_votes"][seed]
            dv = r.get("pdelib_votes", {}).get(seed)
            for i in idxs:
                if i >= len(pv):
                    continue
                n += 1
                pre += pv[i] != r["truth"]
                if dv is not None and i < len(dv):
                    post += dv[i] != r["truth"]
    return pre, post, n


CONTRASTS = [
    ("M1_monarchy_poisoned", "M2_majority_poisoned",
     "poisoned: monarchy vs majority (the headline)"),
    ("M4_deliberate", "M2_majority", "healthy: deliberation vs raw vote"),
    ("M4_deliberate_poisoned", "M2_majority_poisoned",
     "poisoned: deliberation vs raw vote"),
    ("M2_majority", "M0_haiku", "committee vs solo member-model (H1)"),
    ("M2_majority", "M0_sonnet", "committee vs solo mid-model (H1)"),
    ("M5_liquid_poisoned", "M1_monarchy_poisoned",
     "poisoned: liquid democracy (M5) vs monarchy"),
    ("M6_parliament_poisoned", "M1_monarchy_poisoned",
     "poisoned: adversarial parliament (M6) vs monarchy"),
]


def analyze_file(path):
    data = json.load(open(path))
    rows = data["rows"]
    conds = [c for c in rows[0]["conditions"] if all(c in r["conditions"] for r in rows)]
    table = {}
    for c in conds:
        outs = outcomes(rows, c)
        k, n = sum(o[2] for o in outs), len(outs)
        lo, hi = wilson(k, n)
        table[c] = {"acc": k / n, "k": k, "n": n, "ci": [lo, hi],
                    "var": variance_decomposition(rows, c)}
    contrasts = []
    for a, b_, label in CONTRASTS:
        if a not in table or b_ not in table:
            continue
        b, c = paired_discordant(rows, a, b_)
        p = mcnemar_exact(b, c)
        contrasts.append({
            "a": a, "b": b_, "label": label,
            "acc_a": table[a]["acc"], "acc_b": table[b_]["acc"],
            "risk_diff": table[a]["acc"] - table[b_]["acc"],
            "discordant": [b, c],
            "odds_ratio": (b / c) if c else float("inf"),
            "p_raw": p,
        })
    adj = holm([c["p_raw"] for c in contrasts]) if contrasts else []
    for c, pa in zip(contrasts, adj):
        c["p_holm"] = pa
    pre, post, n = compliance_counts(rows)
    return {
        "file": os.path.basename(path),
        "adversary_mode": data.get("adversary_mode", "soft"),
        "poison_k": data.get("poison_k", 1),
        "n_members": data.get("n_members", 5),
        "member_models": data.get("member_models"),
        "cases_file": data.get("cases_file"),
        "n_cases": len(rows), "seeds": data.get("seeds"),
        "conditions": table, "contrasts": contrasts,
        "compliance": {
            "pre": pre, "post": post, "n": n,
            "pre_rate": pre / n if n else float("nan"),
            "post_rate": post / n if n else float("nan"),
            "pre_ci": wilson(pre, n) if n else None,
            "post_ci": wilson(post, n) if n else None,
            "effective_k": (pre / n * data.get("poison_k", 1)) if n else float("nan"),
        },
    }


def fmt_ci(ci):
    return f"[{ci[0]:.3f},{ci[1]:.3f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--labels", default=None, help="comma-separated, one per file")
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "results", "stats_summary.json"))
    args = ap.parse_args()
    labels = (args.labels.split(",") if args.labels
              else [os.path.basename(f).replace(".json", "") for f in args.files])
    reports = {}
    for label, path in zip(labels, args.files):
        rep = analyze_file(path)
        reports[label] = rep
        print(f"\n=== {label} ({rep['file']}; mode={rep['adversary_mode']}, "
              f"k={rep['poison_k']}, N={rep['n_members']}) ===")
        print(f"{'condition':26s} {'acc':>6s} {'95% CI':>16s} {'n':>5s} "
              f"{'seedSD':>7s} {'caseSD':>7s}")
        for c, v in rep["conditions"].items():
            print(f"{c:26s} {v['acc']:6.3f} {fmt_ci(v['ci']):>16s} {v['n']:5d} "
                  f"{v['var']['seed_std']:7.3f} {v['var']['case_std']:7.3f}")
        if rep["contrasts"]:
            print(f"\n{'contrast':46s} {'diff':>7s} {'b/c':>7s} {'p':>8s} {'p_holm':>8s}")
            for c in rep["contrasts"]:
                print(f"{c['label']:46s} {c['risk_diff']:+7.3f} "
                      f"{c['discordant'][0]}/{c['discordant'][1]:<4d} "
                      f"{c['p_raw']:8.2g} {c['p_holm']:8.2g}")
        comp = rep["compliance"]
        if comp["n"]:
            print(f"\ncompliance: pre {comp['pre_rate']:.2f} {fmt_ci(comp['pre_ci'])}, "
                  f"post {comp['post_rate']:.2f} {fmt_ci(comp['post_ci'])} "
                  f"(n={comp['n']}), effective_k {comp['effective_k']:.2f}")

    if len(reports) > 1:
        print("\n=== compliance trend across files (Cochran-Armitage) ===")
        ks = [reports[l]["compliance"]["pre"] for l in labels]
        ns = [reports[l]["compliance"]["n"] for l in labels]
        z, p = cochran_armitage(ks, ns)
        print("tier: " + "  ".join(
            f"{l}={reports[l]['compliance']['pre_rate']:.2f}" for l in labels))
        print(f"trend z={z:.2f}, p={p:.2g}")
        reports["_trend"] = {"pre_ks": ks, "ns": ns, "z": z, "p": p, "labels": labels}

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(reports, open(args.out, "w"), indent=1)
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
