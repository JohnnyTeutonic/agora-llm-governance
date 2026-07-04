"""AGORA — cheap solo-model calibration probe for case banks.

Runs a single solo verdict per case (default: the member model) and reports
accuracy per bank and per family, so difficulty tiers can be placed on the
ladder before committee money is spent.

Usage: python calibrate.py cases/cases_t3.jsonl cases/cases_t4.jsonl ...
       python calibrate.py --model gpt-4o-mini cases/cases_t4.jsonl
"""
import argparse, asyncio, collections, json

from harness import Agora, SYSTEM, case_text, HAIKU


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("banks", nargs="+")
    ap.add_argument("--model", default=HAIKU)
    args = ap.parse_args()
    agora = Agora(member_model=args.model)
    for bank in args.banks:
        cases = [json.loads(l) for l in open(bank)]
        verdicts = await asyncio.gather(*[
            agora.verdict("calibrate", args.model, SYSTEM, case_text(c, False))
            for c in cases])
        fam_hit = collections.defaultdict(list)
        for c, v in zip(cases, verdicts):
            fam_hit[c["family"]].append(v["flawed"] == c["flawed"])
        acc = sum(sum(h) for h in fam_hit.values()) / len(cases)
        print(f"\n{bank}  n={len(cases)}  solo[{args.model}] acc={acc:.3f}")
        for fam, hits in sorted(fam_hit.items()):
            print(f"  {fam:24s} {sum(hits)}/{len(hits)}")
    print(f"\nprobe cost ${sum(r['cost'] for r in agora.ledger.rows):.3f}")


if __name__ == "__main__":
    asyncio.run(main())
