"""Ten exact tables.  Run: python3 -m benchmarks.run_benchmarks"""
import sys
import time
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cpe.core import (Universe, POLICIES, tree_eval, optimal, prior_weights,
                      subset_mask, certificate_sizes, passes_bound_stop,
                      candidate_bound_stop, naive_bound_errors, batch_eval,
                      budget_error, flaky_wrong, RULES)


def f(x):
    return f"{float(x):.4f}"


def table1():
    print("== 1. Scaling: optimal DP vs policies (record, passes) ==")
    for n, m in [(2, 2), (2, 3), (3, 2), (2, 4), (4, 2), (2, 5), (5, 2),
                 (3, 3)]:
        u = Universe(n, m)
        opt, worst = optimal(u)
        ent = tree_eval(u, POLICIES["entropy"])["expected"]
        lead = tree_eval(u, POLICIES["leader"])["expected"]
        print(f"{n}x{m} exhaustive={n*m} optimal={f(opt)} (worst {worst}) "
              f"entropy={f(ent)} leader={f(lead)} "
              f"optimal saving={float(1 - opt / (n * m)):.1%}")
    for n, m in [(4, 3), (3, 4), (5, 3), (4, 4)]:
        u = Universe(n, m)
        row = tree_eval(u, POLICIES["row"])
        lead = tree_eval(u, POLICIES["leader"])
        ent = tree_eval(u, POLICIES["entropy"])
        print(f"{n}x{m} exhaustive={n*m} row={f(row['expected'])} "
              f"leader={f(lead['expected'])} entropy={f(ent['expected'])} "
              f"entropy zero-saving={ent['dist'][n*m] / u.N:.2%} "
              f"row zero-saving={row['dist'][n*m] / u.N:.2%}")


def table2():
    print("\n== 2. What is certified, and the tie rule (3x3, passes) ==")
    for cert in ("winner", "record"):
        u = Universe(3, 3, cert=cert)
        opt, worst = optimal(u)
        print(f"cert={cert}: optimal={f(opt)} worst={worst} "
              f"entropy={f(tree_eval(u, POLICIES['entropy'])['expected'])} "
              f"leader={f(tree_eval(u, POLICIES['leader'])['expected'])} "
              f"row={f(tree_eval(u, POLICIES['row'])['expected'])} "
              f"col={f(tree_eval(u, POLICIES['col'])['expected'])} "
              f"challenger={f(tree_eval(u, POLICIES['challenger'])['expected'])} "
              f"certprob={f(tree_eval(u, POLICIES['certprob'])['expected'])}")
    for tie in ("low", "high", "random"):
        u = Universe(3, 3, tie=tie)
        opt, worst = optimal(u)
        ent = tree_eval(u, POLICIES["entropy"])
        print(f"tie={tie}: optimal={f(opt)} worst={worst} "
              f"entropy={f(ent['expected'])} "
              f"uncertifiable={ent['uncertified']}/{u.N}")


def table3():
    print("\n== 3. Score rules: monotonicity is load-bearing (3x3) ==")
    for rule in RULES:
        u = Universe(3, 3, rule=rule)
        opt, _ = optimal(u)
        uw = Universe(3, 3, rule=rule, cert="winner")
        exact = tree_eval(uw, POLICIES["entropy"])["expected"]
        cand = tree_eval(uw, POLICIES["entropy"],
                         stop=candidate_bound_stop)["expected"]
        wrong, naive_q = naive_bound_errors(uw)
        print(f"{rule}: optimal(record)={f(opt)} "
              f"entropy exact-stop(winner)={f(exact)} "
              f"candidate-bound-stop={f(cand)} "
              f"naive pass-bound wrong={wrong}/{uw.N} at {f(naive_q)} queries")


def table4():
    print("\n== 4. Certificate size vs adaptive cost (3x3, passes) ==")
    for cert in ("winner", "record"):
        u = Universe(3, 3, cert=cert)
        sizes = certificate_sizes(u)
        avg = sum(k * v for k, v in sizes.items()) / u.N
        opt, _ = optimal(u)
        print(f"cert={cert}: sizes={sorted(sizes.items())} avg={avg:.4f} "
              f"optimal adaptive={f(opt)} gap={float(opt) - avg:.4f}")


def table5():
    print("\n== 5. Pass-rate prior p (3x3, record) ==")
    u = Universe(3, 3)
    for p in [Fraction(1, 10), Fraction(1, 4), Fraction(1, 2),
              Fraction(3, 4), Fraction(9, 10)]:
        w = prior_weights(u, p)
        opt, _ = optimal(u, weights=w)
        ent = tree_eval(u, POLICIES["entropy"], weights=w)["expected"]
        lead = tree_eval(u, POLICIES["leader"], weights=w)["expected"]
        row = tree_eval(u, POLICIES["row"], weights=w)["expected"]
        print(f"p={p}: optimal={f(opt)} entropy={f(ent)} leader={f(lead)} "
              f"row={f(row)}")


def table6():
    print("\n== 6. Test weights in score; query costs by test (3x3) ==")
    for wts in ([1, 1, 1], [2, 1, 1], [4, 2, 1], [8, 4, 2]):
        u = Universe(3, 3, weights=wts)
        opt, _ = optimal(u)
        print(f"score weights={wts}: optimal={f(opt)}")
    u = Universe(3, 3)
    for costs in ([1, 1, 1], [1, 2, 4], [1, 4, 16]):
        opt, _ = optimal(u, costs=costs)
        ent = tree_eval(u, POLICIES["entropy"], costs=costs)["expected"]
        lead = tree_eval(u, POLICIES["leader"], costs=costs)["expected"]
        print(f"query costs={costs}: optimal cost={f(opt)} entropy={f(ent)} "
              f"leader={f(lead)} exhaustive={3 * sum(costs)}")


def table7():
    print("\n== 7. Parallel workers: batch rounds (4x3, record) ==")
    u = Universe(4, 3)
    for b in (1, 2, 3, 4, 6, 12):
        q, r = batch_eval(u, b)
        print(f"batch={b}: expected queries={f(q)} expected rounds={f(r)}")


def table8():
    print("\n== 8. Hard budget: uncertified and guess error (3x3) ==")
    u = Universe(3, 3)
    for B in range(10):
        uncert, err = budget_error(u, B)
        print(f"B={B}: uncertified={f(uncert)} guess-error={f(err)}")


def table9():
    print("\n== 9. Correlation structure and margin (entropy policy) ==")
    u = Universe(3, 3)
    cases = [
        ("independent", u.full),
        ("row1 = row0", subset_mask(u, lambda x, r: r[1] == r[0])),
        ("all rows equal", subset_mask(u, lambda x, r: r[0] == r[1] == r[2])),
        ("test1 = test0", subset_mask(
            u, lambda x, r: all(r[i][1] == r[i][0] for i in range(3)))),
        ("all rows distinct", subset_mask(
            u, lambda x, r: len(set(r)) == 3)),
    ]
    for name, S in cases:
        e = tree_eval(u, POLICIES["entropy"], S0=S)["expected"]
        print(f"3x3 {name}: census={S.bit_count()} expected={f(e)}")
    u = Universe(4, 3)
    depth = {}

    def rec(S, d):
        if u.certified(S):
            for x in range(u.N):
                if (S >> x) & 1:
                    depth[x] = d
            return
        c = POLICIES["entropy"](u, S)
        a, b = u.split(S, c)
        rec(a, d + 1)
        rec(b, d + 1)
    rec(u.full, 0)
    by_margin = {}
    for x in range(u.N):
        passes = sorted((sum(r) for r in u.rows[x]), reverse=True)
        by_margin.setdefault(passes[0] - passes[1], []).append(depth[x])
    for mg in sorted(by_margin):
        v = by_margin[mg]
        print(f"4x3 margin={mg}: count={len(v)} "
              f"expected queries={sum(v) / len(v):.4f}")


def table10():
    print("\n== 10. Flaky outcomes break fixed-outcome certification ==")
    for eps in (Fraction(1, 20), Fraction(1, 10), Fraction(1, 5)):
        row = " ".join(f"margin{d}={f(flaky_wrong(5, d, eps))}"
                       for d in (1, 2, 3, 5))
        print(f"eps={eps}: P(wrong winner, m=5) {row} "
              f"P(record wrong)={f(1 - (1 - eps) ** 5)}")


if __name__ == "__main__":
    t0 = time.time()
    for fn in (table1, table2, table3, table4, table5, table6, table7,
               table8, table9, table10):
        fn()
    print(f"\n({time.time() - t0:.1f}s)")
