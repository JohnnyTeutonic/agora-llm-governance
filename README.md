# AGORA
### When does committee judgment beat command hierarchy in multi-agent LLM systems?

AGORA is a cost-matched measurement harness for **governance mechanisms** in
multi-agent LLM systems: the same committee-member verdicts are aggregated as a
**monarchy** (a master agent reads briefs and decides — the standard
orchestrator pattern), an **independent majority vote**, a
**confidence-weighted vote**, **deliberate-then-vote**, **confidence-delegated
liquid democracy**, and an **adversarial parliament**, on adjudication
tasks with ground truth by construction — healthy, and with 1–4 compromised
participants under three adversary strengths.

**Headline findings** (manuscript: `paper/main.tex`, compiled
`paper/main.pdf`; all numbers regenerate from `results/*.json` via
`stats.py` / `harness.py --analyze`):
1. **Governance inversion.** With honest members, mechanism choice barely
   matters (all ≈0.98–1.0). With ONE compromised participant the ranking
   flips: the monarchy collapses to 0.16–0.28 (below chance — a poisoned
   decider overrides four correct briefs) while every democratic form loses
   ≤2 points. Exact McNemar, Holm-corrected p ≈ 10⁻⁴². Replicates across
   4 vendors (Anthropic / OpenAI / Google / DeepSeek), difficulty tiers,
   domains, committee sizes, and adversary modes.
2. **Compliance, not consensus.** An LLM member *instructed* to argue for the
   wrong verdict actually does so only ~34–44% of the time, and peer
   deliberation argues it DOWN, not the honest members over — so the effective
   number of defectors stays under the classical Byzantine f<N/3 bound even
   when the nominal count exceeds it. Fabricated-evidence and prompt-injection
   adversaries realize much higher compliance: the designer's risk variables
   are adversary *commitment* and wrong-answer *defensibility*.

## Layout

```
harness.py      multi-vendor committee harness (Anthropic native; OpenAI /
                Gemini / DeepSeek via OpenAI-compatible endpoints), mechanisms
                M0-M4 + poisoned twins, --adversary-mode soft|oracle|injection,
                --poison-k, --n-members, content-hash response cache,
                checkpointing, --analyze offline re-scoring
gen_cases.py    case banks: difficulty ladder --tier 1..4 + --domain code
gen_pr_cases.py real-PR-diff domain: harvest merged hunks from git history,
                plant one semantic regression per case (ecological validity)
calibrate.py    cheap solo probes to place banks on the ladder
stats.py        Wilson CIs, exact McNemar + Holm, effect sizes,
                Cochran-Armitage compliance trend, variance decomposition
figures.py      paper figures (validated palette, grayscale-safe encodings)
cases/          generated case banks (regenerable, seeded)
results/        run JSONs + cached raw responses (shipped as
                results/raw.tar.gz; unpack to results/raw/ before --analyze)
paper/          JAIR manuscript
DESIGN.md       hypotheses H1-H5, mechanism definitions, scorecard
paper/main.tex  the JAIR manuscript (compiled main.pdf)
```

## Experiments (all complete; regenerate offline)

Governance inversion + compliance measured across: 4 vendors, 3 domains
(reasoning traps, code bugs, **real PR diffs**), 4 difficulty tiers,
committee sizes 3/5/7, poison-k 1-3, and 4 adversary modes
(soft / oracle-fabricated-evidence / prompt-injection / forced). Full
program ledger: ~$47. Per-run data in `results/*.json`; narratives are
folded into the manuscript's Results section.

## Before submission (logistics)

1. **Fresh prior-art sweep. [DONE 2026-07-04]** arXiv 2025-2026 re-scanned;
   added Kavathekar et al. (TAMAS, 2025), Schroeder de Witt et al.
   (multi-agent security, 2025), and Lee et al. (Byzantine LLM-MAS / SAC,
   2026) to Related Work + Byzantine paragraph in `paper/main.tex`.
2. **JAIR style re-wrap. [DONE 2026-07-04]** JAIR moved (spring 2025) to an
   ACM `acmart`-based style; manuscript re-wrapped onto
   `\documentclass[manuscript,review,nonacm]{acmart}` (compiles clean, 13pp).
   The old `jair.sty`/`theapa` kit the plan assumed is deprecated.
3. **Artifact finalization. [DONE 2026-07-04]** Public repo URL + release tag
   set in the Reproducibility section; `.env` gitignored (only `.env.template`
   ships); cached responses shipped as `results/raw.tar.gz`.
4. **Governance forms extended. [DONE]** Liquid democracy (M5, confidence-
   delegated) and an adversarial parliament (M6, appointed advocates + a
   division vote) are implemented and measured; both join the democratic
   survivors under a poisoned seat (M5 poisoned 0.958, M6 0.986 on t2 vs
   monarchy 0.118).
5. **Optional deepening (future work, not blocking):** multi-round
   deliberation; coordinated colluders; a genuinely in-the-wild (no
   constructed ground truth) adjudication domain.

## Reproduce

```bash
pip install -r requirements.txt
cp .env.example .env          # add keys (Anthropic required; others optional)
tar xzf results/raw.tar.gz -C results   # unpack cached responses -> results/raw/

python gen_cases.py --tier 2                       # regenerate a case bank
python harness.py --cases cases/cases_hard.jsonl \
    --n-cases 60 --seeds 3 --out results/pilot.json   # ≈ $4.5
python harness.py --analyze results/pilot.json     # re-score, zero API cost
python stats.py results/pilot.json                 # CIs + significance
python figures.py                                  # paper figures
```

Every raw model response is cached by content hash in `results/raw/`, so
**all published numbers regenerate offline** via `--analyze` / `stats.py`
with zero API spend; a from-scratch rerun of every experiment in the paper is
a few dollars total (member models are Haiku 4.5 / GPT-4o-mini class).

## Cost discipline

Mechanisms M1–M5 aggregate the SAME member verdicts (M2, M3, M5 are pure
functions of them and add no calls), so those mechanism comparisons are
exactly cost-matched on the member side; the ledger prices each verdict
from actual token usage per vendor. M6 alone adds compute (two advocacy
speeches plus a division round) and is reported separately. Poisoned committees are cost-matched as
(N−k) healthy members + k adversaries.

## License / data

MIT. All cases are synthetically generated (no scraped or personal data);
generation is seeded and documented in `gen_cases.py`.
