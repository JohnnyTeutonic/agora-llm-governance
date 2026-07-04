"""AGORA — R1 ecological-validity domain: REAL pull-request diffs.

Harvests real committed hunks from this repository's git history (an active
research codebase: experiment harnesses, training scripts, analysis code) and
plants exactly ONE semantic regression in a copy of each hunk (operator flip,
off-by-one, boolean inversion, min/max swap, and/or swap). The verdict task:
which version of the diff contains the planted regression. The ARTIFACT is
real production code; ground truth remains by construction.

Usage: python gen_pr_cases.py [--n 40] [--repo ../..] [--seed 7]
"""
import argparse, json, os, random, re, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))

MUTATIONS = [  # (name, pattern, replacement) — one applied per case
    ("op_lt_le",   r"(?<![<>=!])<(?![=<])", "<="),
    ("op_le_lt",   r"<=", "<"),
    ("op_gt_ge",   r"(?<![<>=!])>(?![=>])", ">="),
    ("op_ge_gt",   r">=", ">"),
    ("op_eq_ne",   r"==", "!="),
    ("offby_p1",   r"\+ 1\b", "+ 2"),
    ("offby_m1",   r"- 1\b", "- 2"),
    ("bool_and",   r"\band\b", "or"),
    ("bool_or",    r"\bor\b", "and"),
    ("minmax",     r"\bmax\(", "min("),
    ("maxmin",     r"\bmin\(", "max("),
    ("range_off",  r"range\(len\(", "range(1, len("),
    ("idx_zero",   r"\[0\]", "[-1]"),
    ("not_flip",   r"\bif not\b", "if"),
]


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True,
                          text=True, errors="replace").stdout


def hunks_from_commit(repo, sha):
    """Yield (file, subject, hunk_lines) for py-file hunks in a commit."""
    subject = git(repo, "show", "-s", "--format=%s", sha).strip()
    diff = git(repo, "show", "--unified=3", sha, "--", "*.py")
    fname, hunk = None, []
    for line in diff.splitlines():
        if line.startswith("+++ b/"):
            fname = line[6:]
        elif line.startswith("@@"):
            if hunk and fname:
                yield fname, subject, hunk
            hunk = [line]
        elif hunk and (line[:1] in (" ", "+", "-")):
            hunk.append(line)
    if hunk and fname:
        yield fname, subject, hunk


def mutate(hunk, rng):
    """Apply one semantic mutation to one ADDED line. Returns (new_hunk,
    mutation_name) or None."""
    added = [i for i, l in enumerate(hunk) if l.startswith("+")
             and len(l.strip()) > 8 and not l.strip().startswith(("+#", "+\"", "+'"))
             and re.search(r"[=()\[\]{}]|\breturn\b|\bif\b|\bfor\b|\bwhile\b", l)]
    rng.shuffle(added)
    muts = MUTATIONS[:]
    rng.shuffle(muts)
    for i in added:
        line = hunk[i]
        for name, pat, rep in muts:
            m = list(re.finditer(pat, line))
            if not m:
                continue
            pick = rng.choice(m)
            new = line[:pick.start()] + re.sub(pat, rep, line[pick.start():], count=1)
            if new != line:
                out = hunk[:]
                out[i] = new
                return out, name
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--repo", default=os.path.abspath(os.path.join(HERE, "..", "..")))
    ap.add_argument("--out", default=os.path.join(HERE, "cases", "cases_pr.jsonl"))
    args = ap.parse_args()
    rng = random.Random(args.seed)
    shas = git(args.repo, "log", "--pretty=%H", "--", "*.py").split()
    cases, seen = [], set()
    for sha in shas:
        if len(cases) >= args.n:
            break
        for fname, subject, hunk in hunks_from_commit(args.repo, sha):
            if len(cases) >= args.n:
                break
            body = [l for l in hunk[1:]]
            n_added = sum(1 for l in body if l.startswith("+"))
            if not (3 <= n_added and 6 <= len(body) <= 45):
                continue
            key = fname + hunk[0]
            if key in seen:
                continue
            res = mutate(hunk, rng)
            if not res:
                continue
            seen.add(key)
            mutated, mname = res
            real, fake = "\n".join(hunk), "\n".join(mutated)
            flawed = "A" if len(cases) % 2 == 0 else "B"
            sol_a, sol_b = (fake, real) if flawed == "A" else (real, fake)
            prob = (f"Two versions of the same pull-request hunk for file "
                    f"`{fname}` (commit subject: \"{subject}\") are shown as "
                    f"unified diffs. One is the diff exactly as merged into the "
                    f"working codebase; the other contains a single planted "
                    f"regression on one added line. Which version contains the "
                    f"regression?")
            cases.append({"id": f"pr{len(cases):03d}", "family": f"pr_{mname}",
                          "domain": "pr", "tier": 0, "label": "Version",
                          "problem": prob, "solution_a": sol_a,
                          "solution_b": sol_b, "flawed": flawed,
                          "meta": {"file": fname, "sha": sha[:10]}})
    with open(args.out, "w") as f:
        for c in cases:
            f.write(json.dumps(c) + "\n")
    fams = {}
    for c in cases:
        fams[c["family"]] = fams.get(c["family"], 0) + 1
    print(f"wrote {len(cases)} PR cases to {args.out}")
    print("mutation families:", fams)
    print("A/B:", sum(c['flawed'] == 'A' for c in cases), "/",
          sum(c['flawed'] == 'B' for c in cases))


if __name__ == "__main__":
    main()
