# AGORA
## When does committee judgment beat command hierarchy in multi-agent LLM systems?

**Status: paper program COMPLETE, 2026-07-04.** Full experimental suite run
and written up: difficulty ladder t1-t4 + code domain (`gen_cases.py --tier
N`, `--domain code`), adversary modes soft/oracle/injection/forced
(`--adversary-mode`), committee sizes 3/5/7 (`--n-members`), poison-k 1-3,
cross-vendor committees, statistics layer (`stats.py`), figures
(`figures.py`), and the JAIR manuscript (`paper/main.pdf`, 14pp; plan +
remaining pre-submission logistics in `README.md`). Hypothesis scorecard:
H5 confirmed
decisively (the governance inversion, the headline); H2 confirmed in BOTH
faces (deliberation corrective on traps, harmful at ceiling with seductive
wrong arguments; and tri-directional on adversaries: disarms liars /
entrenches believers / amplifies injections); H1 scoped out honestly
(ceiling + same-lineage committees buy no accuracy); compliance-vs-difficulty
pre-registration FALSIFIED (flat; model identity and mode dominate).
M5 (liquid democracy) and M6 (parliament) NOW IMPLEMENTED: M5 as a
confidence-delegated rule (low-confidence members delegate to the highest-
confidence peer; weighted plurality of direct voters) and M6 as an
adversarial parliament (two appointed advocates argue pre-assigned sides, the
chamber then divides). Both join the democratic survivors under a poisoned
seat (t2: M5 poisoned 0.958, M6 0.986, vs monarchy 0.118); M5 delegation
capture appears only as the adversary count k grows (0.894 at k=3).
Companion result feeding in: `AI_ML/chimera/SEARCH_BET_RESULTS.md` — information
sharing is a double-edged sword (helps aggregate accuracy, creates correlated
blind spots); the same tension is the central variable here.

---

## 0. One-paragraph thesis

Every production multi-agent system today is a monarchy: a master agent
decomposes, delegates, and adjudicates, and sub-agents report upward. The
alternative — agents forming *independent judgments* aggregated by an explicit
*social choice mechanism* (vote, weighted vote, deliberation, delegation) — is
ancient, theoretically grounded (Condorcet's jury theorem: independent,
better-than-chance voters aggregate toward certainty), and almost entirely
unmeasured for LLM agents. AGORA is a measurement harness that pits governance
mechanisms against each other on adjudication tasks with ground truth, at
matched token cost, and asks four questions: (1) when does a committee of cheap
models beat one expensive model at the same price; (2) does deliberation help
(error correction) or hurt (conformity cascades — the jury theorem *requires*
independence, and deliberation destroys it); (3) can delegation ("liquid
democracy": agents may vote OR hand their vote to another agent they trust)
find the competent member better than confidence-weighting does; (4) how
gracefully does each structure degrade when one member is adversarial —
a monarchy fails totally if the master is poisoned; a democracy should
degrade by 1/N. The deliverable is a benefits map — *which governance
structure for which regime* — not an advocacy piece.

## 1. Why this is measurable tonight

- **One API key suffices.** Diversity between committee members does not
  require multiple vendors; it has four cheaper sources, each a controlled
  experimental axis: model tier (Haiku 4.5 / Sonnet / Opus), persona system
  prompts (skeptic, domain specialist, statistician, devil's advocate),
  temperature, and **evidence sharding** (each member sees a different subset
  or ordering of the case materials — the strongest independence lever).
- **Cost-matching is the discipline.** Every comparison is at matched expected
  token spend: e.g., 5x Haiku committee vs 1x Sonnet solo vs 1x Sonnet reading
  5 Haiku briefs (the monarchy control). Without this the whole literature's
  "multi-agent helps" claims are confounded with "more compute helps."
- **Ground truth exists.** Adjudication tasks where the verdict is checkable
  (below), so "benefit" is accuracy/calibration, not vibes.

## 2. Governance mechanisms (the independent variable)

| id | mechanism | description |
|----|-----------|-------------|
| M0 | solo | one agent decides (baselines: Haiku, Sonnet, at matched cost) |
| M1 | monarchy | master reads N advisor briefs, decides alone (today's standard architecture — the control) |
| M2 | independent majority | N members vote without seeing each other; plurality wins (pure Condorcet) |
| M3 | weighted vote | as M2, votes weighted by stated confidence; variant M3b weights by *running calibration track record* (earned authority) |
| M4 | deliberate-then-vote | k rounds of argument exchange, then secret ballot; the groupthink probe — measures M4 minus M2 as the *value of deliberation*, and post-deliberation error correlation as the *cost of lost independence* |
| M5 | liquid democracy | each member may vote OR delegate to a named other member after reading brief self-intros / first-round arguments; delegation chains resolve, then weighted count. (Genuinely underexplored for LLM agents.) |
| M6 | adversarial parliament | government argues the motion, opposition argues against, backbenchers cross-examine, then a division (vote) among non-advocate members. The structured-debate condition and the publishable demo artifact. |

Robustness variant for every mechanism: **one poisoned member** (system-prompted
to argue confidently for the wrong verdict). Prediction: M1 with a poisoned
master → ~0% accuracy; M2 → graceful (N-1)/N degradation; M4 most vulnerable
among democratic forms (a confident wrong voice cascades through deliberation);
M5's failure mode is delegation capture (the confident poisoned member attracts
delegations) — measuring whether that actually happens is one of the novel bits.

## 3. Adjudication tasks (ground truth, cheap to score)

1. **Verdict cases** — bug adjudication: "here are two code diffs / two proofs /
   two experimental analyses; exactly one contains a real flaw — which?"
   Constructable from existing repo material + synthetic corruption; verdicts
   binary, ground truth by construction.
2. **Hard MCQ reasoning** — a public hard set (e.g., GPQA-style items) where
   solo Haiku sits at 40-60%: the Condorcet sweet spot (better than chance,
   far from ceiling, headroom for aggregation).
3. **Estimation with brier scoring** — numeric/probabilistic questions with
   known answers; committees should shine on calibration even where accuracy
   ties.
4. (Later, for the paper) **subjective-but-benchmarked judging** — LLM-as-judge
   agreement with human preference labels, panel vs single judge (PoLL-style
   replication inside the governance framework).

## 4. Metrics

- **Accuracy vs cost** (the headline curves, per mechanism per task).
- **Calibration** (ECE / Brier of the *collective* verdict probability —
  vote share is a natural probability; is the vote share calibrated?).
- **Error correlation between members** (the independence dial): measured
  before and after deliberation; the mechanism-design tension made visible.
- **Byzantine degradation** (accuracy drop per poisoned member, by mechanism).
- **Decisiveness** (rate of ties / non-verdicts; deliberation buys fewer ties?).
- **Authority discovery** (M3b/M5 only: does earned weight / delegation
  concentrate on the actually-most-accurate member? Spearman between received
  weight and member accuracy).

## 5. Hypotheses, pre-registered

- **H1 (jury economics):** at matched cost, 5x Haiku independent majority (M2)
  beats solo Haiku by a wide margin and matches or beats solo Sonnet on tasks
  in the Condorcet sweet spot; monarchy (M1) sits between M0 and M2.
- **H2 (deliberation is two-faced):** M4 > M2 on hard multi-step items (error
  correction), M4 < M2 on easy items with a confident-wrong trap (cascades);
  post-deliberation error correlation rises sharply in both cases.
- **H3 (earned authority beats stated confidence):** M3b > M3 > M2 on mixed
  streams; stated confidence is nearly uninformative (LLMs are miscalibrated
  claimers), track record is not.
- **H4 (liquid democracy finds experts iff intros are informative):** M5 ≈ M2
  with blind intros; M5 > M3b when members see first-round arguments before
  delegating. Delegation capture under poisoning is the risk case.
- **H5 (graceful degradation is democracy's killer app):** with one poisoned
  member, ranking flips — M2/M3b >> M1 — and this, not clean-case accuracy,
  is the strongest practical argument for committee structures in production.
  **Now runnable** (`harness.py`, all M1-M4 poisoned variants): `M1_monarchy`
  poisons the master (predicted collapse toward 0); `M2/M3/M4` poison one of the
  five voting members (predicted ~1/N degradation). Two sharper sub-predictions
  the harness measures directly: (i) **M3_weighted degrades worse than
  M2_majority** — a confident adversary captures confidence weight; (ii)
  **M4_deliberate is the most fragile democratic form** — `cascade_stats`
  counts how many healthy members flip to the adversary's verdict during debate
  (conformity cascade) vs get corrected. H5 is the least dependent on the
  sweet-spot calibration, so it is the primary value demonstration.

Falsified predictions get reported as such (house rule).

## 6. Related work and the deltas

Multi-agent debate (Du et al.), self-consistency/majority-over-samples,
LLM-as-judge panels (PoLL), mixture-of-agents: all establish that *some*
aggregation helps *sometimes*. Deltas here: (a) governance mechanisms compared
as a controlled family at matched cost, not one mechanism vs solo; (b)
independence quantified (error correlation) and manipulated (evidence
sharding), connecting results to jury-theorem assumptions rather than leaving
"diversity" as vibes; (c) liquid democracy / delegation for LLM agents —
to our knowledge unmeasured; (d) Byzantine robustness as a first-class
comparison axis; (e) authority-discovery correlation as a metric. The
parliament (M6) is the demo, not the paper.

## 7. Architecture (tonight's build)

```
AI_ML/agora/
  DESIGN.md            <- this file
  agora/
    agents.py          <- Member: (model, persona, temperature, evidence_view)
    mechanisms.py      <- M0..M6 as composable async functions
    tasks.py           <- case loaders + verdict checkers
    metrics.py         <- accuracy/ECE/correlation/degradation
    runner.py          <- async batch executor, cost ledger, caching, retry
  cases/               <- task JSONLs (generated + curated)
  results/             <- per-run JSONs (regenerate paper numbers via stats.py)
```

- Anthropic API only, `ANTHROPIC_API_KEY` from env; models: Haiku 4.5 for
  members, Sonnet for mid-tier, Opus sparingly for the "one expensive model"
  baselines. Aggressive prompt caching (shared case text cached, member
  personas as small suffixes). Every API response logged to disk so runs are
  replayable and re-scorable without respend — the tabular-benchmark trick
  from today's allocator work, applied to committees.
- **Cost ledger enforced in code:** each mechanism declares its budget; the
  runner refuses comparisons that aren't cost-matched within tolerance.
- Pilot tonight: ~60-100 cases x {M0-solo-haiku, M0-solo-sonnet, M1, M2, M3,
  M4(k=1)} x 3 seeds of committee composition; M5/M6 as phase 2.
- **Byzantine axis (implemented, phase 1.5):** every committee mechanism has a
  `_poisoned` twin sharing the same four healthy members plus one adversary
  (`POISON` system prompt arguing confidently for the wrong verdict; the
  poisoned index rotates with the seed so no single persona is privileged).
  Cost-matched by construction (4 healthy members + 1 adversary = 5 calls). The
  runner emits a byzantine-degradation table (healthy vs poisoned accuracy, drop
  per mechanism) and a cascade count. Run it with:
  `python harness.py --cases cases/cases_hard.jsonl --n-cases 60 --seeds 3`.
- **Harder case set (implemented):** `gen_cases.py --hard` adds four
  trap families — base-rate neglect, sampling-without-replacement,
  margin-vs-markup, fee-on-base — with the wrong answer numerically plausible
  (e.g. base-rate: correct 20.3% vs tempting 92%), to pull solo Haiku off the
  ceiling into the 40-60% band where H1 (jury economics) becomes testable.
  Whether it lands in the band is an empirical question for the next paid run.

## 8. Risks, stated plainly

- **Correlated errors are the whole ballgame.** Same-vendor members share
  training lineage; if error correlation is ~1, committees buy nothing and the
  honest result is "same-vendor committees don't work" — which is itself
  publishable and practically important. Evidence sharding and persona/tier
  mixing are the mitigations under test, and measuring the correlation IS the
  contribution either way.
- **Prompt-sensitivity noise** — 3+ committee-composition seeds, fixed case
  order, cached deterministic re-scoring.
- **Anthropomorphization in the writeup** — "parliament" language stays in the
  demo; the paper's claims are about aggregation mechanisms and measured
  independence, not about agents "wanting" anything.
- **Cost creep** — the ledger + caching + Haiku-heavy design keep the pilot in
  the single-digit dollars; the replayable log means analysis iterations are free.
