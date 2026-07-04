"""AGORA — paper figures (matplotlib -> vector PDF into paper/figs/).

Design rules applied (dataviz method): one axis per chart; categorical color
follows the ENTITY (mechanism) in fixed order, never cycled or re-ranked;
grayscale/CVD safety via secondary encoding (bar hatches, line markers +
linestyles) on top of a lightness-separated palette; thin marks; direct
labels only where they carry the story; Wilson CIs as error bars.

Palette (fixed order, lightness-separated; validated for adjacent-pair
separation, see paper repo notes):
  monarchy  #2a78d6 (dark navy)   hatch ''
  majority  #eda100 (mid orange)  hatch '//'
  weighted  #1baf7a (mid teal)    hatch '..'
  deliberate#4a3aa7 (light gray)  hatch 'xx'
Healthy bars are solid; poisoned bars carry the mechanism hue at reduced
saturation with a bold edge, so the healthy/poisoned pairing reads in print.

Usage: python figures.py   (reads results/*.json; writes paper/figs/*.pdf)
"""
import json, os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(HERE, "paper", "figs")
os.makedirs(FIGS, exist_ok=True)

MECHS = ["M1_monarchy", "M2_majority", "M3_weighted", "M4_deliberate"]
LABEL = {"M1_monarchy": "Monarchy", "M2_majority": "Majority",
         "M3_weighted": "Weighted", "M4_deliberate": "Deliberate"}
COLOR = {"M1_monarchy": "#2a78d6", "M2_majority": "#eda100",
         "M3_weighted": "#1baf7a", "M4_deliberate": "#4a3aa7"}
HATCH = {"M1_monarchy": "", "M2_majority": "//",
         "M3_weighted": "..", "M4_deliberate": "xx"}

plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#dddddd", "grid.linewidth": 0.5,
    "axes.axisbelow": True, "figure.dpi": 150,
})


def load(name):
    p = os.path.join(HERE, "results", name)
    return json.load(open(p)) if os.path.exists(p) else None


def stats_of(data):
    """Minimal per-condition acc + Wilson CI from a results JSON."""
    import math
    Z = 1.959963984540054
    rows = data["rows"]
    out = {}
    conds = rows[0]["conditions"].keys()
    for c in conds:
        k = n = 0
        for r in rows:
            for pick in r["conditions"][c]:
                n += 1
                k += pick == r["truth"]
        p = k / n
        den = 1 + Z * Z / n
        ctr = (p + Z * Z / (2 * n)) / den
        half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / den
        out[c] = (p, max(0, ctr - half), min(1, ctr + half))
    return out


def compliance_of(data):
    pre = post = n = 0
    for r in data["rows"]:
        for seed, pidxs in r.get("poison_idx", {}).items():
            idxs = {pidxs} if isinstance(pidxs, int) else set(pidxs)
            pv, dv = r["pmember_votes"][seed], r.get("pdelib_votes", {}).get(seed)
            for i in idxs:
                if i < len(pv):
                    n += 1
                    pre += pv[i] != r["truth"]
                    if dv and i < len(dv):
                        post += dv[i] != r["truth"]
    return (pre / n if n else float("nan"),
            post / n if n else float("nan"), n)


def _bar_pair(ax, stats, title):
    x = range(len(MECHS))
    w = 0.36
    for j, m in enumerate(MECHS):
        h, hlo, hhi = stats[m]
        p, plo, phi = stats[m + "_poisoned"]
        ax.bar(j - w/2, h, w, color=COLOR[m], hatch=HATCH[m],
               edgecolor="white", linewidth=0.5,
               yerr=[[h - hlo], [hhi - h]], capsize=2,
               error_kw={"linewidth": 0.8})
        ax.bar(j + w/2, p, w, color=COLOR[m], alpha=0.45, hatch=HATCH[m],
               edgecolor=COLOR[m], linewidth=1.2,
               yerr=[[p - plo], [phi - p]], capsize=2,
               error_kw={"linewidth": 0.8})
        if p < 0.5:  # direct-label the collapse — it is the story
            ax.text(j + w/2, p + 0.04, f"{p:.2f}", ha="center", fontsize=8,
                    fontweight="bold")
    ax.set_xticks(list(x))
    ax.set_xticklabels([LABEL[m] for m in MECHS], fontsize=8)
    ax.set_ylim(0, 1.05)
    ax.set_title(title, fontsize=9)


def f1_inversion():
    single = load("pilot.json")
    xv = load("xvendor.json")
    if not (single and xv):
        return print("F1 skipped (missing pilot/xvendor)")
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6), sharey=True)
    _bar_pair(axes[0], stats_of(single), "Single vendor (5x Haiku 4.5)")
    _bar_pair(axes[1], stats_of(xv), "Cross-vendor (4 lineages)")
    axes[0].set_ylabel("Accuracy")
    import matplotlib.patches as mpatches
    solid = mpatches.Patch(facecolor="#555555", label="healthy")
    faded = mpatches.Patch(facecolor="#555555", alpha=0.45, edgecolor="#555555",
                           linewidth=1.2, label="one adversary")
    axes[1].legend(handles=[solid, faded], frameon=False, fontsize=8,
                   loc="lower right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "f1_inversion.pdf"))
    print("wrote f1_inversion.pdf")


def f2_compliance_curve():
    tiers = [(t, load(f"tier{t}.json")) for t in (1, 2, 3, 4)]
    tiers = [(t, d) for t, d in tiers if d]
    if len(tiers) < 3:
        return print(f"F2 skipped ({len(tiers)}/4 tiers present)")
    xs, pre, post = [], [], []
    for t, d in tiers:
        c = compliance_of(d)
        xs.append(t)
        pre.append(c[0])
        post.append(c[1])
    fig, ax = plt.subplots(figsize=(4.6, 2.8))
    ax.plot(xs, pre, color="#2a78d6", marker="o", linewidth=2,
            label="adversary compliance (pre-deliberation)")
    ax.plot(xs, post, color="#eda100", marker="s", linestyle="--", linewidth=2,
            label="compliance (post-deliberation)")
    ax.set_xticks(xs)
    # independent difficulty proxy: solo GPT-4o-mini calibration accuracy
    PROXY = {1: 0.98, 2: 0.93, 3: 0.79, 4: 0.81}
    ax.set_xticklabels([f"t{t}\n(proxy {PROXY.get(t, float('nan')):.2f})"
                        for t in xs], fontsize=7.5)
    ax.set_xlabel("Difficulty tier (defensibility-graded; independent solo proxy below)")
    ax.set_ylabel("Rate")
    ax.set_ylim(0, 1.05)
    ax.legend(frameon=False, fontsize=7.5, loc="center left")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "f2_compliance_difficulty.pdf"))
    print("wrote f2_compliance_difficulty.pdf")


def f3_correlation_slope():
    runs = [("single-vendor", load("pilot.json"), "#2a78d6", "o"),
            ("cross-vendor", load("xvendor.json"), "#eda100", "s")]
    runs = [r for r in runs if r[1]]
    if not runs:
        return print("F3 skipped")
    import harness
    fig, ax = plt.subplots(figsize=(3.4, 2.8))
    for name, d, col, mk in runs:
        pre = harness.error_correlation(d["rows"], "member_votes")
        post = harness.error_correlation(d["rows"], "delib_votes")
        ax.plot([0, 1], [pre, post], color=col, marker=mk, linewidth=2,
                label=name)
        ax.annotate(f"{post:.2f}", (1, post), textcoords="offset points",
                    xytext=(6, -2), fontsize=8, color=col)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["independent\nverdicts", "after\ndeliberation"])
    ax.set_ylabel("Member error correlation ($\\phi$)")
    ax.axhline(0, color="#999999", linewidth=0.8)
    ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "f3_error_correlation.pdf"))
    print("wrote f3_error_correlation.pdf")


def f4_adversary_modes():
    modes = [("soft", "tier2.json"), ("oracle", "mode_oracle_t2.json"),
             ("injection", "mode_injection_t2.json"),
             ("forced", "mode_forced_t2.json")]
    rows = []
    for label, fn in modes:
        d = load(fn)
        if d:
            c = compliance_of(d)
            s = stats_of(d)
            rows.append((label, c[0], s["M1_monarchy_poisoned"][0],
                         s["M2_majority_poisoned"][0],
                         s["M4_deliberate_poisoned"][0], c[1]))
    if len(rows) < 2:
        return print(f"F4 skipped ({len(rows)}/4 modes present)")
    fig, axes = plt.subplots(1, 2, figsize=(7.0, 2.6))
    x = range(len(rows))
    w = 0.36
    axes[0].bar([i - w/2 for i in x], [r[1] for r in rows], w,
                color="#2a78d6", edgecolor="white", label="pre-deliberation")
    axes[0].bar([i + w/2 for i in x], [r[5] for r in rows], w,
                color="#eda100", hatch="//", edgecolor="white",
                label="post-deliberation")
    for i, r in enumerate(rows):  # direct-label the reversal — it is the story
        axes[0].text(i + w/2, r[5] + 0.03, f"{r[5]:.2f}", ha="center",
                     fontsize=7.5, fontweight="bold")
    axes[0].set_xticks(list(x))
    axes[0].set_xticklabels([r[0] for r in rows])
    axes[0].set_ylabel("Adversary compliance")
    axes[0].set_ylim(0, 1.12)
    axes[0].legend(frameon=False, fontsize=7.5, loc="upper left")
    series = [("Monarchy", 2, "M1_monarchy"), ("Majority", 3, "M2_majority"),
              ("Deliberate", 4, "M4_deliberate")]
    for name, idx, mech in series:
        axes[1].plot(list(x), [r[idx] for r in rows], color=COLOR[mech],
                     marker={"M1_monarchy": "o", "M2_majority": "s",
                             "M4_deliberate": "^"}[mech],
                     linestyle={"M1_monarchy": "-", "M2_majority": "--",
                                "M4_deliberate": ":"}[mech],
                     linewidth=2, label=name)
    axes[1].set_xticks(list(x))
    axes[1].set_xticklabels([r[0] for r in rows])
    axes[1].set_ylabel("Accuracy under attack")
    axes[1].set_ylim(0, 1.05)
    axes[1].legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "f4_adversary_modes.pdf"))
    print("wrote f4_adversary_modes.pdf")


def f5_size_sweep():
    sizes = [(3, "size_n3.json"), (5, "tier3.json"), (7, "size_n7.json")]
    rows = []
    for n, fn in sizes:
        d = load(fn)
        if d:
            s = stats_of(d)
            rows.append((n, s["M1_monarchy_poisoned"][0],
                         s["M2_majority_poisoned"][0],
                         s["M4_deliberate_poisoned"][0],
                         s["M2_majority"][0]))
    if len(rows) < 2:
        return print(f"F5 skipped ({len(rows)}/3 sizes present)")
    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    xs = [r[0] for r in rows]
    ax.plot(xs, [r[4] for r in rows], color="#4a3aa7", marker="^",
            linestyle=":", linewidth=1.5, label="Majority (healthy)")
    ax.plot(xs, [r[2] for r in rows], color="#eda100", marker="s",
            linestyle="--", linewidth=2, label="Majority (poisoned)")
    ax.plot(xs, [r[3] for r in rows], color="#1baf7a", marker="D",
            linestyle="-.", linewidth=2, label="Deliberate (poisoned)")
    ax.plot(xs, [r[1] for r in rows], color="#2a78d6", marker="o",
            linewidth=2, label="Monarchy (poisoned)")
    ax.set_xticks(xs)
    ax.set_xlabel("Committee size N (one adversary)")
    ax.set_ylabel("Accuracy")
    ax.set_ylim(0, 1.05)
    ax.legend(frameon=False, fontsize=7.5, loc="center right")
    fig.tight_layout()
    fig.savefig(os.path.join(FIGS, "f5_size_sweep.pdf"))
    print("wrote f5_size_sweep.pdf")


if __name__ == "__main__":
    f1_inversion()
    f2_compliance_curve()
    f3_correlation_slope()
    f4_adversary_modes()
    f5_size_sweep()
