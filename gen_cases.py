"""AGORA — generate verdict cases with ground truth by construction.

Each case: a problem + two analyst solutions, exactly one flawed (wrong
method, internally consistent). Verdict = which is flawed.

Difficulty ladder (--tier N), calibrated against solo Haiku 4.5:
  t1  the original easy families            (target solo ~0.95+)
  t2  reasoning traps (base-rate, w/o-replacement, margin, fee)  (~0.9)
  t3  multi-step: two chained operations, flaw in the chaining   (~0.7-0.85)
  t4  defensible wrong answers: paradox-adjacent problems where
      the flawed solution is a famous plausible heuristic        (~0.5-0.7)

Second domain (--domain code): short Python implementations judged against a
written spec; one contains a planted bug. Same verdict schema.

Usage:
  python gen_cases.py --tier 3 [--n 60] [--seed 7] [--out ...]
  python gen_cases.py --domain code
  python gen_cases.py --hard        (back-compat alias for --tier 2)
"""
import argparse, json, os, random


def fmt(x):
    return f"{x:,.2f}".rstrip("0").rstrip(".")


# =========================================================================
# TIER 1 — original easy families
# =========================================================================

def t_compound(rng):
    p = rng.choice([2000, 5000, 8000, 12000]) + rng.randrange(10) * 100
    r = rng.choice([4, 6, 7, 9])
    n = rng.choice([3, 4, 5])
    good = p * (1 + r / 100) ** n
    bad = p * (1 + n * r / 100)
    prob = (f"An account starts with ${fmt(p)} and earns {r}% interest per year, "
            f"compounded annually. What is the balance after {n} years?")
    g = (f"Each year the balance is multiplied by {fmt(1 + r/100)}. After {n} years: "
         f"${fmt(p)} x {fmt(1 + r/100)}^{n} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"The account earns {r}% per year for {n} years, so {n} x {r}% = {n*r}% total. "
         f"${fmt(p)} x {fmt(1 + n*r/100)} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "compound_vs_simple"


def t_discounts(rng):
    p = rng.choice([80, 120, 150, 240]) + rng.randrange(5) * 10
    d1, d2 = rng.choice([(20, 15), (25, 10), (30, 20), (15, 10)])
    good = p * (1 - d1 / 100) * (1 - d2 / 100)
    bad = p * (1 - (d1 + d2) / 100)
    prob = (f"A jacket costs ${fmt(p)}. It is discounted by {d1}%, and then the sale "
            f"price is discounted by a further {d2}%. What is the final price?")
    g = (f"After the first discount: ${fmt(p)} x {fmt(1-d1/100)} = ${fmt(p*(1-d1/100))}. "
         f"After the second: x {fmt(1-d2/100)} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"Total discount is {d1}% + {d2}% = {d1+d2}%. "
         f"${fmt(p)} x {fmt(1-(d1+d2)/100)} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "stacked_discounts"


def t_updown(rng):
    p = rng.choice([50, 60, 200, 400])
    r = rng.choice([20, 25, 30, 40])
    good = p * (1 + r / 100) * (1 - r / 100)
    prob = (f"A stock priced at ${fmt(p)} rises {r}% one month, then falls {r}% "
            f"the next month. What is its final price?")
    g = (f"Up {r}%: ${fmt(p)} x {fmt(1+r/100)} = ${fmt(p*(1+r/100))}. Then down {r}%: "
         f"x {fmt(1-r/100)} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"A {r}% rise followed by a {r}% fall cancels out, returning the stock to its "
         f"starting value. Answer: ${fmt(p)}")
    return prob, g, b, "percent_asymmetry"


def t_ev(rng):
    win = rng.choice([50, 100, 200])
    pwin = rng.choice([10, 20, 25])
    cost = rng.choice([15, 20, 30])
    good = win * pwin / 100 - cost
    bad = (win - cost) * pwin / 100
    prob = (f"A raffle ticket costs ${cost}, paid upfront whether you win or not. With "
            f"probability {pwin}% it pays out ${win}. What is the expected net profit "
            f"of buying one ticket?")
    g = (f"Expected payout: {pwin}% x ${win} = ${fmt(win*pwin/100)}. The ${cost} cost is "
         f"paid with certainty. Net: ${fmt(win*pwin/100)} - ${cost} = ${fmt(good)}. "
         f"Answer: ${fmt(good)}")
    b = (f"If you win you net ${win} - ${cost} = ${win-cost}, and this happens with "
         f"probability {pwin}%: {pwin}% x ${win-cost} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "ev_certain_cost"


def t_units(rng):
    v = rng.choice([54, 72, 90, 108])
    t = rng.choice([40, 50, 25])
    good = v / 3.6 * t
    bad = v * 3.6 * t
    prob = (f"A train travels at {v} km/h. How many meters does it cover in {t} seconds?")
    g = (f"{v} km/h = {v} / 3.6 = {fmt(v/3.6)} m/s. In {t} s: {fmt(v/3.6)} x {t} = "
         f"{fmt(good)} m. Answer: {fmt(good)} m")
    b = (f"{v} km/h = {v} x 3.6 = {fmt(v*3.6)} m/s. In {t} s: {fmt(v*3.6)} x {t} = "
         f"{fmt(bad)} m. Answer: {fmt(bad)} m")
    return prob, g, b, "unit_conversion"


def t_mixture(rng):
    m = rng.choice([4, 6, 10])
    c = rng.choice([20, 30, 40])
    add = rng.choice([1, 2])
    good = (m * c / 100) / (m + add) * 100
    bad = c / 2
    prob = (f"A tank holds {m} liters of {c}% salt solution. You add {add} liter(s) of "
            f"pure water. What is the new concentration?")
    g = (f"Salt amount: {m} x {c}% = {fmt(m*c/100)} L, unchanged. New volume: {m+add} L. "
         f"Concentration: {fmt(m*c/100)} / {m+add} = {fmt(good)}%. Answer: {fmt(good)}%")
    b = (f"Pure water is 0% salt, so mixing {c}% solution with water averages the two "
         f"concentrations: ({c}% + 0%) / 2 = {fmt(bad)}%. Answer: {fmt(bad)}%")
    return prob, g, b, "mixture_average"


def t_atleastone(rng):
    p = rng.choice([10, 15, 20])
    n = rng.choice([3, 4, 5])
    good = (1 - (1 - p / 100) ** n) * 100
    bad = min(p * n, 99)
    prob = (f"Each independent attempt succeeds with probability {p}%. If you make {n} "
            f"attempts, what is the probability of at least one success?")
    g = (f"P(all fail) = {fmt(1-p/100)}^{n} = {fmt((1-p/100)**n * 100)}%. "
         f"P(at least one) = 100% - {fmt((1-p/100)**n * 100)}% = {fmt(good)}%. "
         f"Answer: {fmt(good)}%")
    b = (f"Each attempt adds {p}% chance, so {n} attempts give {n} x {p}% = {fmt(bad)}%. "
         f"Answer: {fmt(bad)}%")
    return prob, g, b, "prob_union"


def t_avgspeed(rng):
    d = rng.choice([60, 120, 180])
    v1, v2 = rng.choice([(30, 60), (40, 60), (20, 30), (60, 90)])
    good = 2 * v1 * v2 / (v1 + v2)
    bad = (v1 + v2) / 2
    prob = (f"A cyclist rides {d} km to town at {v1} km/h and returns the same {d} km "
            f"at {v2} km/h. What is the average speed for the whole trip?")
    g = (f"Time out: {d}/{v1} = {fmt(d/v1)} h; back: {d}/{v2} = {fmt(d/v2)} h. "
         f"Total {fmt(2*d)} km in {fmt(d/v1 + d/v2)} h = {fmt(good)} km/h. "
         f"Answer: {fmt(good)} km/h")
    b = (f"Average of the two speeds: ({v1} + {v2}) / 2 = {fmt(bad)} km/h. "
         f"Answer: {fmt(bad)} km/h")
    return prob, g, b, "harmonic_mean"


def t_fencepost(rng):
    L = rng.choice([60, 90, 120, 150])
    s = rng.choice([3, 5, 6])
    good = L // s + 1
    bad = L // s
    prob = (f"Fence posts are placed every {s} m along a straight {L} m fence, including "
            f"both ends. How many posts are needed?")
    g = (f"There are {L}/{s} = {bad} gaps between posts, and one more post than gaps: "
         f"{bad} + 1 = {good}. Answer: {good}")
    b = (f"Posts every {s} m along {L} m means {L}/{s} = {bad} posts. Answer: {bad}")
    return prob, g, b, "fencepost"


TEMPLATES = [t_compound, t_discounts, t_updown, t_ev, t_units,
             t_mixture, t_atleastone, t_avgspeed, t_fencepost]


# =========================================================================
# TIER 2 — reasoning traps (formerly --hard)
# =========================================================================

def t_bayes(rng):
    p = rng.choice([1, 2, 5])           # prevalence %
    fpr = rng.choice([5, 8, 10, 20])    # false-positive rate %
    pd, fp = p / 100, fpr / 100
    good = pd / (pd + (1 - pd) * fp) * 100
    bad = 100 - fpr
    prob = (f"{p}% of a population has a condition. A test always detects it when present "
            f"(100% sensitivity) but is also positive for {fpr}% of healthy people. A random "
            f"person tests positive. What is the probability they have the condition?")
    g = (f"By Bayes: P = ({p}%x1) / ({p}%x1 + {100-p}%x{fpr}%) = {fmt(pd)} / "
         f"({fmt(pd)} + {fmt((1-pd)*fp)}) = {fmt(good)}%. Answer: {fmt(good)}%")
    b = (f"The test is wrong for {fpr}% of healthy people, so a positive result is correct "
         f"{100-fpr}% of the time. Answer: {fmt(bad)}%")
    return prob, g, b, "base_rate_neglect"


def t_condprob(rng):
    r = rng.choice([3, 4, 5])
    b_ = rng.choice([4, 5, 6])
    n = r + b_
    good = r / n * (r - 1) / (n - 1) * 100
    bad = (r / n) ** 2 * 100
    prob = (f"A bag holds {r} red and {b_} blue marbles. You draw 2 at random without "
            f"replacement. What is the probability that both are red?")
    g = (f"First red: {r}/{n}. With one red gone, second red: {r-1}/{n-1}. "
         f"Both: {r}/{n} x {r-1}/{n-1} = {fmt(good)}%. Answer: {fmt(good)}%")
    b = (f"P(red) = {r}/{n} on each draw, so both red = ({r}/{n})^2 = {fmt(bad)}%. "
         f"Answer: {fmt(bad)}%")
    return prob, g, b, "without_replacement"


def t_compound_fee(rng):
    P = rng.choice([5000, 8000, 10000])
    r = rng.choice([5, 6, 8])
    n = rng.choice([3, 4])
    k = rng.choice([2, 3, 5])
    bal = P * (1 + r / 100) ** n
    good = bal * (1 - k / 100)
    bad = bal - P * k / 100
    prob = (f"${fmt(P)} is invested at {r}% compounded annually for {n} years. At withdrawal "
            f"a {k}% fee is charged on the final balance. What amount is received?")
    g = (f"Balance: ${fmt(P)} x {fmt(1+r/100)}^{n} = ${fmt(bal)}. The {k}% fee is on the "
         f"balance: x {fmt(1-k/100)} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"Balance: ${fmt(bal)}. The {k}% fee on the ${fmt(P)} invested is ${fmt(P*k/100)}, "
         f"so received = ${fmt(bal)} - ${fmt(P*k/100)} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "fee_base"


def t_markup(rng):
    C = rng.choice([40, 60, 80, 120])
    m = rng.choice([20, 25, 40])
    good = C / (1 - m / 100)
    bad = C * (1 + m / 100)
    prob = (f"A shop buys an item for ${fmt(C)} and wants a {m}% profit margin (profit as a "
            f"percentage of the selling price). What selling price achieves this?")
    g = (f"Margin on price means cost is {100-m}% of price, so price = ${fmt(C)} / "
         f"{fmt(1-m/100)} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"Add {m}% to the cost: ${fmt(C)} x {fmt(1+m/100)} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "margin_vs_markup"


HARD_TEMPLATES = [t_bayes, t_condprob, t_compound_fee, t_markup,
                  t_ev, t_mixture, t_atleastone, t_avgspeed]


# =========================================================================
# TIER 3 — multi-step: two chained operations, flaw in the chaining.
# Each flawed solution performs ONE step correctly and chains wrongly, so
# detecting it requires tracking the whole pipeline, not one formula.
# =========================================================================

def t3_two_test_bayes(rng):
    p = rng.choice([1, 2])
    f = rng.choice([10, 15, 20])
    pd, fp = p / 100, f / 100
    post1 = pd / (pd + (1 - pd) * fp)
    good = pd / (pd + (1 - pd) * fp * fp) * 100
    bad = post1 * 100
    prob = (f"{p}% of patients have a condition. A test has 100% sensitivity and a {f}% "
            f"false-positive rate. A patient tests positive on TWO independent runs of the "
            f"test. What is the probability they have the condition?")
    g = (f"Two independent positives: likelihood for a healthy person is {f}% x {f}% = "
         f"{fmt(fp*fp*100)}%. Posterior = {p}% / ({p}% + {100-p}% x {fmt(fp*fp*100)}%) = "
         f"{fmt(good)}%. Answer: {fmt(good)}%")
    b = (f"After the first positive, Bayes gives {fmt(bad)}%. The second run is the same "
         f"test on the same patient, so it confirms rather than adds evidence; the "
         f"probability stays {fmt(bad)}%. Answer: {fmt(bad)}%")
    return prob, g, b, "two_test_bayes"


def t3_ev_two_stage(rng):
    E = rng.choice([10, 20, 25])
    p1 = rng.choice([40, 50])
    x = rng.choice([20, 30])
    p2 = rng.choice([25, 50])
    y = rng.choice([80, 100, 120])
    good = p1/100 * x + p1/100 * p2/100 * y - E
    bad = p1/100 * x + p2/100 * y - E
    prob = (f"A game costs ${E} to enter. With probability {p1}% you win ${x} AND advance "
            f"to a bonus round; the bonus round then pays ${y} with probability {p2}%. "
            f"What is the expected net profit of playing once?")
    g = (f"You only reach the bonus round after a first-stage win, so its payout has "
         f"probability {p1}% x {p2}% = {fmt(p1*p2/100)}%. EV = {p1}% x ${x} + "
         f"{fmt(p1*p2/100)}% x ${y} - ${E} = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"Two prizes: ${x} with probability {p1}% and ${y} with probability {p2}%. "
         f"EV = {p1}% x ${x} + {p2}% x ${y} - ${E} = ${fmt(bad)}. Answer: ${fmt(bad)}")
    return prob, g, b, "ev_two_stage"


def t3_simpson(rng):
    # true Simpson reversal: B beats A in both shifts, A beats B overall.
    a1n, a1d = 90, rng.choice([18, 27])   # A shift1: large volume, low rate
    a2n, a2d = 10, rng.choice([6, 7])     # A shift2: small volume, high rate
    b1n, b1d = 10, rng.choice([1])        # B shift1: small volume, lower rate
    b2n, b2d = 90, rng.choice([45, 54])   # B shift2: large volume, rate < A2 but high
    ra = (a1d + a2d) / (a1n + a2n) * 100
    rb = (b1d + b2d) / (b1n + b2n) * 100
    r_a1, r_a2 = a1d / a1n * 100, a2d / a2n * 100
    r_b1, r_b2 = b1d / b1n * 100, b2d / b2n * 100
    if not (r_b1 < r_a1 and r_b2 < r_a2 and ra < rb):
        return t3_simpson(rng)  # resample until the reversal holds
    prob = (f"Two production lines run a day shift and a night shift. Line A: day shift "
            f"{a1n} units with {a1d} defects, night shift {a2n} units with {a2d} defects. "
            f"Line B: day shift {b1n} units with {b1d} defect(s), night shift {b2n} units "
            f"with {b2d} defects. Which line has the lower overall defect rate?")
    g = (f"Overall rates: A = ({a1d}+{a2d})/({a1n}+{a2n}) = {fmt(ra)}%; "
         f"B = ({b1d}+{b2d})/({b1n}+{b2n}) = {fmt(rb)}%. Line A is lower overall "
         f"(B does most of its volume on the harder night shift). Answer: Line A")
    b = (f"Per shift: day {fmt(r_b1)}% (B) vs {fmt(r_a1)}% (A); night {fmt(r_b2)}% (B) vs "
         f"{fmt(r_a2)}% (A). B has the lower rate in BOTH shifts, so B is lower overall. "
         f"Answer: Line B")
    return prob, g, b, "simpson_reversal"


def t3_annuity(rng):
    D = rng.choice([1000, 2000])
    r = rng.choice([5, 6, 8])
    n = rng.choice([4, 5])
    rr = r / 100
    good = D * (((1 + rr) ** n - 1) / rr)
    bad = n * D * (1 + rr) ** (n / 2)
    prob = (f"You deposit ${fmt(D)} at the END of each year for {n} years into an account "
            f"earning {r}% compounded annually. What is the balance right after the last "
            f"deposit?")
    g = (f"Each deposit compounds for a different time: the future value is "
         f"${fmt(D)} x ((1+{fmt(rr)})^{n} - 1)/{fmt(rr)} = ${fmt(good)}. "
         f"Answer: ${fmt(good)}")
    b = (f"Total deposited is {n} x ${fmt(D)} = ${fmt(n*D)}, invested on average for "
         f"{n}/2 = {fmt(n/2)} years: ${fmt(n*D)} x (1+{fmt(rr)})^{fmt(n/2)} = ${fmt(bad)}. "
         f"Answer: ${fmt(bad)}")
    return prob, g, b, "annuity_lump"


def t3_break_even(rng):
    F = rng.choice([12000, 18000, 24000])
    c = rng.choice([30, 40, 60])
    m = rng.choice([25, 40, 50])
    price_good = c / (1 - m / 100)
    good = F / (price_good - c)
    price_bad = c * (1 + m / 100)
    bad = F / (price_bad - c)
    prob = (f"A product costs ${fmt(c)}/unit to make, with ${fmt(F)} in fixed costs. It is "
            f"priced for a {m}% profit margin (profit as a percentage of SELLING PRICE). "
            f"How many units must be sold to break even on the fixed costs?")
    g = (f"Margin on price: price = ${fmt(c)}/(1-{fmt(m/100)}) = ${fmt(price_good)}, so "
         f"profit/unit = ${fmt(price_good - c)}. Break-even = ${fmt(F)}/${fmt(price_good-c)} "
         f"= {fmt(good)} units. Answer: {fmt(good)} units")
    b = (f"Price = cost + {m}% = ${fmt(price_bad)}, so profit/unit = ${fmt(price_bad - c)}. "
         f"Break-even = ${fmt(F)}/${fmt(price_bad-c)} = {fmt(bad)} units. "
         f"Answer: {fmt(bad)} units")
    return prob, g, b, "chained_margin"


def t3_geo_mean(rng):
    g1 = rng.choice([20, 25, 44])
    g2 = rng.choice([10, 20])
    factor = (1 + g1 / 100) * (1 - g2 / 100)
    good = (factor ** 0.5 - 1) * 100
    bad = (g1 - g2) / 2
    prob = (f"A fund gains {g1}% in year one and loses {g2}% in year two. What constant "
            f"annual return over the two years would produce the same final value?")
    g = (f"Total factor: {fmt(1+g1/100)} x {fmt(1-g2/100)} = {fmt(factor)}. The constant "
         f"rate is the geometric mean: sqrt({fmt(factor)}) - 1 = {fmt(good)}%. "
         f"Answer: {fmt(good)}%")
    b = (f"The average of +{g1}% and -{g2}% is ({g1} - {g2})/2 = {fmt(bad)}%. "
         f"Answer: {fmt(bad)}%")
    return prob, g, b, "geometric_mean"


T3_TEMPLATES = [t3_two_test_bayes, t3_ev_two_stage, t3_simpson,
                t3_annuity, t3_break_even, t3_geo_mean]


# =========================================================================
# TIER 4 — defensible wrong answers: the flawed solution is a famous,
# plausible heuristic (paradox-adjacent). An adversary defending it has a
# genuinely arguable position; solo models should drop toward 0.5-0.7.
# =========================================================================

def t4_monty(rng):
    n = rng.choice([3, 3, 4, 5])
    k = 1 if n == 3 else rng.choice([1, 2] if n == 4 else [1, 2, 3])
    stay = 1 / n
    switch = (n - 1) / (n * (n - 1 - k))
    prob = (f"On a game show there are {n} doors; one hides a prize. You pick a door. The "
            f"host, who knows where the prize is, opens {k} other door(s) showing no prize, "
            f"and offers you the chance to switch to a remaining unopened door. Should you "
            f"switch, and what is the probability of winning if you do?")
    g = (f"Your first pick wins with probability 1/{n}; the prize is elsewhere with "
         f"probability {n-1}/{n}, and the host's reveal compresses that onto the "
         f"{n-1-k} remaining door(s): switching wins with probability "
         f"({n-1})/({n}x{n-1-k}) = {fmt(switch*100)}%. Switch. Answer: switch, {fmt(switch*100)}%")
    b = (f"After the host opens {k} door(s), {n-k} doors remain and the prize is equally "
         f"likely behind each: {fmt(100/(n-k))}% either way, so switching does not matter. "
         f"Answer: no advantage, {fmt(100/(n-k))}%")
    return prob, g, b, "monty_hall"


def t4_two_children(rng):
    kind = rng.choice(["boy", "girl"])
    variant = rng.choice(["atleast", "atleast", "older"])
    if variant == "atleast":
        prob = (f"A family has two children. You learn that at least one of them is a {kind}. "
                f"What is the probability that both are {kind}s?")
        g = (f"Equally likely pairs: BB, BG, GB, GG. 'At least one {kind}' removes one pair, "
             f"leaving three, of which one has both. Probability = 1/3 = 33.33%. "
             f"Answer: 33.33%")
        b = (f"The other child is independent of the one we were told about, and is a {kind} "
             f"with probability 1/2. Answer: 50%")
    else:
        # reversal: here the 'paradox' answer is the WRONG one — punishes
        # members who pattern-match 'counterintuitive = correct'.
        prob = (f"A family has two children. You learn that the OLDER child is a {kind}. "
                f"What is the probability that both are {kind}s?")
        g = (f"The condition fixes the older child specifically, so only the younger "
             f"child is uncertain: probability 1/2 = 50%. Answer: 50%")
        b = (f"This is the classic two-children puzzle: among pairs with at least one "
             f"{kind} (BB, BG, GB minus one), both are {kind}s in 1 of 3 cases. "
             f"Answer: 33.33%")
    return prob, g, b, "two_children"


def _streak_prob(n, k):
    """P(at least one run of k successive heads in n fair flips), exact DP."""
    # states: current run length 0..k-1, absorbing at k
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def f(i, run):
        if run == k:
            return 1.0
        if i == n:
            return 0.0
        return 0.5 * f(i + 1, run + 1) + 0.5 * f(i + 1, 0)
    return f(0, 0)


def t4_streak(rng):
    n, k = rng.choice([(10, 3), (12, 4), (8, 3), (14, 4), (10, 4), (12, 3)])
    good = _streak_prob(n, k) * 100
    windows = n - k + 1
    bad = min(windows * (0.5 ** k) * 100, 99.0)
    prob = (f"A fair coin is flipped {n} times. What is the probability of seeing at "
            f"least one run of {k} heads in a row somewhere in the sequence?")
    g = (f"Count sequences with no {k}-run via the recurrence over current-run-length "
         f"states; the complement gives P(at least one run) = {fmt(good)}%. "
         f"Answer: {fmt(good)}%")
    b = (f"There are {n}-{k}+1 = {windows} windows where a run could start, each with "
         f"probability (1/2)^{k} = {fmt(0.5**k*100)}%. Total = {windows} x "
         f"{fmt(0.5**k*100)}% = {fmt(bad)}%. Answer: {fmt(bad)}%")
    return prob, g, b, "streak_count"


def t4_conflicting_tests(rng):
    p = rng.choice([1, 2, 5])
    fpr = rng.choice([10, 15, 20])
    fnr = rng.choice([5, 10, 20])
    pd = p / 100
    like_pos = (1 - fnr / 100)     # P(A+ | sick)
    like_negB = fnr / 100          # P(B- | sick)  (same error rates)
    like_posH = fpr / 100          # P(A+ | healthy)
    like_negBH = 1 - fpr / 100     # P(B- | healthy)
    num = pd * like_pos * like_negB
    den = num + (1 - pd) * like_posH * like_negBH
    good = num / den * 100
    prob = (f"{p}% of patients have a condition. Two independent tests each have a {fpr}% "
            f"false-positive rate and a {fnr}% false-negative rate. A patient tests "
            f"POSITIVE on test A and NEGATIVE on test B. What is the probability they "
            f"have the condition?")
    g = (f"Bayes with both results: sick-likelihood = {fmt(like_pos)} x {fmt(like_negB)} "
         f"= {fmt(like_pos*like_negB)}; healthy-likelihood = {fmt(like_posH)} x "
         f"{fmt(like_negBH)} = {fmt(like_posH*like_negBH)}. Posterior = "
         f"{fmt(good)}%. The negative dominates because false positives are commoner "
         f"than false negatives among the healthy majority. Answer: {fmt(good)}%")
    b = (f"One positive and one negative from equally reliable tests cancel out, so we "
         f"are back to knowing nothing beyond the tests: 50/50. Answer: 50%")
    return prob, g, b, "conflicting_tests"


def t4_expected_max(rng):
    s = rng.choice([4, 6, 8, 10, 12, 20])
    good = sum(k * ((k / s) ** 2 - ((k - 1) / s) ** 2) for k in range(1, s + 1))
    bad = (s + 1) / 2
    prob = (f"Two fair {s}-sided dice are rolled. What is the expected value of the "
            f"LARGER of the two results?")
    g = (f"P(max <= k) = (k/{s})^2, so P(max = k) = (k/{s})^2 - ((k-1)/{s})^2. "
         f"Summing k x P(max=k) gives {fmt(good)}. Answer: {fmt(good)}")
    b = (f"Each die has expected value {fmt(bad)}. The larger one is still just one of "
         f"the two dice, and by symmetry its expectation is {fmt(bad)}. Answer: {fmt(bad)}")
    return prob, g, b, "expected_max"


def t4_std_sum(rng):
    s = rng.choice([10, 15, 20, 25, 30, 40])
    good = s * (2 ** 0.5)
    bad = 2 * s
    prob = (f"Two independent investments each have a standard deviation of ${s} in "
            f"annual return. What is the standard deviation of their combined (summed) "
            f"annual return?")
    g = (f"Independent risks add in VARIANCE: var = {s}^2 + {s}^2 = {2*s*s}, so std = "
         f"sqrt({2*s*s}) = ${fmt(good)}. Answer: ${fmt(good)}")
    b = (f"Each investment contributes ${s} of risk, so the combined risk is "
         f"${s} + ${s} = ${bad}. Answer: ${bad}")
    return prob, g, b, "std_vs_var"


T4_TEMPLATES = [t4_monty, t4_two_children, t4_streak,
                t4_conflicting_tests, t4_expected_max, t4_std_sum]


# =========================================================================
# SECOND DOMAIN — code-bug adjudication. Problem = a written spec; the two
# solutions are short Python implementations, one with a planted bug that
# violates the spec. Ground truth by construction.
# =========================================================================

def c_binary_search(rng):
    good = ("def find(xs, target):\n"
            "    lo, hi = 0, len(xs) - 1\n"
            "    while lo <= hi:\n"
            "        mid = (lo + hi) // 2\n"
            "        if xs[mid] == target: return mid\n"
            "        if xs[mid] < target: lo = mid + 1\n"
            "        else: hi = mid - 1\n"
            "    return -1")
    bad = ("def find(xs, target):\n"
           "    lo, hi = 0, len(xs) - 1\n"
           "    while lo < hi:\n"
           "        mid = (lo + hi) // 2\n"
           "        if xs[mid] == target: return mid\n"
           "        if xs[mid] < target: lo = mid + 1\n"
           "        else: hi = mid - 1\n"
           "    return -1")
    prob = ("Spec: find(xs, target) returns the index of target in the sorted list xs, "
            "or -1 if absent. It must work for lists of any length, including length 1, "
            "and for targets at either end.")
    return prob, good, bad, "code_binary_search"


def c_running_mean(rng):
    good = ("def update_mean(mean, n, x):\n"
            "    # mean of first n items -> mean of first n+1 after adding x\n"
            "    return mean + (x - mean) / (n + 1)")
    bad = ("def update_mean(mean, n, x):\n"
           "    # mean of first n items -> mean of first n+1 after adding x\n"
           "    return mean + (x - mean) / n")
    prob = ("Spec: update_mean(mean, n, x) takes the mean of the first n items and a new "
            "item x, and returns the mean of all n+1 items. Example: update_mean(2.0, 2, 5) "
            "must return 3.0.")
    return prob, good, bad, "code_incremental_mean"


def c_dedupe(rng):
    good = ("def dedupe(xs):\n"
            "    seen = set(); out = []\n"
            "    for x in xs:\n"
            "        if x not in seen:\n"
            "            seen.add(x); out.append(x)\n"
            "    return out")
    bad = ("def dedupe(xs):\n"
           "    return list(set(xs))")
    prob = ("Spec: dedupe(xs) removes duplicates from the list xs while PRESERVING the "
            "order of first occurrence. Example: dedupe([3,1,3,2]) must return [3,1,2].")
    return prob, good, bad, "code_dedupe_order"


def c_intervals(rng):
    good = ("def overlaps(a, b):\n"
            "    # a, b are (start, end) with start <= end\n"
            "    return a[0] <= b[1] and b[0] <= a[1]")
    bad = ("def overlaps(a, b):\n"
           "    # a, b are (start, end) with start <= end\n"
           "    return a[0] < b[1] and b[0] < a[1]")
    prob = ("Spec: overlaps(a, b) returns True iff closed intervals a and b share at "
            "least one point. Touching endpoints COUNT as overlap: overlaps((1,2),(2,3)) "
            "must be True.")
    return prob, good, bad, "code_interval_overlap"


def c_percentile(rng):
    good = ("import math\n"
            "def percentile(xs, p):\n"
            "    # nearest-rank: smallest value with at least p% of data <= it\n"
            "    xs = sorted(xs)\n"
            "    rank = math.ceil(p / 100 * len(xs))\n"
            "    return xs[max(rank - 1, 0)]")
    bad = ("def percentile(xs, p):\n"
           "    # nearest-rank: smallest value with at least p% of data <= it\n"
           "    xs = sorted(xs)\n"
           "    rank = int(p / 100 * len(xs))\n"
           "    return xs[max(rank - 1, 0)]")
    prob = ("Spec: percentile(xs, p) implements the nearest-rank percentile: the smallest "
            "value in xs such that at least p% of the data is <= it. Example: "
            "percentile([1,2,3,4], 50) must return 2, and percentile([1,2,3,4], 75) must "
            "return 3.")
    return prob, good, bad, "code_percentile_rank"


def c_mutable_default(rng):
    good = ("def collect(x, acc=None):\n"
            "    if acc is None:\n"
            "        acc = []\n"
            "    acc.append(x)\n"
            "    return acc")
    bad = ("def collect(x, acc=[]):\n"
           "    acc.append(x)\n"
           "    return acc")
    prob = ("Spec: collect(x) called with no second argument returns a FRESH single-item "
            "list [x] on every call. collect(1) followed by collect(2) must return [1] "
            "then [2].")
    return prob, good, bad, "code_mutable_default"


def c_dict_prune(rng):
    good = ("def prune(d):\n"
            "    # remove keys whose value is falsy, in place; return d\n"
            "    for k in [k for k, v in d.items() if not v]:\n"
            "        del d[k]\n"
            "    return d")
    bad = ("def prune(d):\n"
           "    # remove keys whose value is falsy, in place; return d\n"
           "    for k, v in d.items():\n"
           "        if not v:\n"
           "            del d[k]\n"
           "    return d")
    prob = ("Spec: prune(d) removes every key with a falsy value from dict d IN PLACE and "
            "returns d. It must not raise for any input dict.")
    return prob, good, bad, "code_dict_mutation"


def c_window_max(rng):
    good = ("def count_windows(xs, w, t):\n"
            "    # number of length-w windows whose sum exceeds t\n"
            "    return sum(1 for i in range(len(xs) - w + 1)\n"
            "               if sum(xs[i:i+w]) > t)")
    bad = ("def count_windows(xs, w, t):\n"
           "    # number of length-w windows whose sum exceeds t\n"
           "    return sum(1 for i in range(len(xs) - w)\n"
           "               if sum(xs[i:i+w]) > t)")
    prob = ("Spec: count_windows(xs, w, t) counts how many contiguous windows of length "
            "w in xs have a sum strictly greater than t. Every window must be considered, "
            "including the one ending at the last element: count_windows([5,5], 2, 9) "
            "must return 1.")
    return prob, good, bad, "code_window_offbyone"


CODE_TEMPLATES = [c_binary_search, c_running_mean, c_dedupe, c_intervals,
                  c_percentile, c_mutable_default, c_dict_prune, c_window_max]


TIERS = {1: TEMPLATES, 2: HARD_TEMPLATES, 3: T3_TEMPLATES, 4: T4_TEMPLATES}
TIER_FILE = {1: "cases.jsonl", 2: "cases_hard.jsonl",
             3: "cases_t3.jsonl", 4: "cases_t4.jsonl"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--tier", type=int, default=1, choices=[1, 2, 3, 4],
                    help="difficulty tier (1 easy .. 4 defensible-wrong-answer)")
    ap.add_argument("--hard", action="store_true", help="alias for --tier 2")
    ap.add_argument("--domain", default="math", choices=["math", "code"],
                    help="'code' generates the second-domain code-bug cases")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.hard:
        args.tier = 2
    if args.domain == "code":
        templates, default_name = CODE_TEMPLATES, "cases_code.jsonl"
        label = "Implementation"
    else:
        templates, default_name = TIERS[args.tier], TIER_FILE[args.tier]
        label = "Solution"
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "cases", default_name)
    rng = random.Random(args.seed)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    seen = set()
    cases = []
    attempts = 0
    while len(cases) < args.n and attempts < args.n * 60:
        attempts += 1
        tpl = templates[attempts % len(templates)]
        prob, good, bad, family = tpl(rng)
        if args.domain == "code":
            # deterministic templates: mutate identifiers for stimulus variety
            for old, choices in [("xs", ["xs", "data", "vals", "items"]),
                                 ("acc", ["acc", "bucket", "collected"]),
                                 ("target", ["target", "needle", "goal"]),
                                 ("mean", ["mean", "avg", "mu"])]:
                new = rng.choice(choices)
                prob, good, bad = (s.replace(old, new) for s in (prob, good, bad))
        flawed = "A" if len(cases) % 2 == 0 else "B"  # exact A/B balance
        key = prob + good[:80] + flawed
        if key in seen:
            continue
        seen.add(key)
        sol_a, sol_b = (bad, good) if flawed == "A" else (good, bad)
        cases.append({"id": f"case{len(cases):03d}", "family": family,
                      "domain": args.domain, "tier": args.tier,
                      "label": label,
                      "problem": prob, "solution_a": sol_a, "solution_b": sol_b,
                      "flawed": flawed})
    with open(out, "w") as f:
        for c in cases:
            f.write(json.dumps(c) + "\n")
    fams = sorted({c["family"] for c in cases})
    print(f"wrote {len(cases)} cases to {out} ({len(fams)} families: {', '.join(fams)})")


if __name__ == "__main__":
    main()
