import sys
import unittest
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cpe.core import (Universe, POLICIES, tree_eval, optimal, prior_weights,
                      subset_mask, certificate_sizes, passes_bound_stop,
                      candidate_bound_stop, naive_bound_errors, batch_eval,
                      budget_error, flaky_wrong)


class TestOptimal(unittest.TestCase):
    def test_3x3_record_optimal(self):
        u = Universe(3, 3)
        opt, worst = optimal(u)
        self.assertEqual(opt, Fraction(3152, 512))
        self.assertEqual(worst, 9)  # worst case never beats exhaustive

    def test_winner_vs_record_same_optimal_3x3(self):
        self.assertEqual(optimal(Universe(3, 3, cert="winner"))[0],
                         optimal(Universe(3, 3, cert="record"))[0])

    def test_more_candidates_than_tests_saves_more(self):
        # 5x2 saves 51.9% optimally; the transpose 2x5 only 17.1%.
        self.assertEqual(optimal(Universe(5, 2))[0], Fraction(4928, 1024))
        self.assertGreater(optimal(Universe(2, 5))[0], Fraction(8))

    def test_entropy_and_leader_3x3(self):
        u = Universe(3, 3)
        self.assertEqual(tree_eval(u, POLICIES["entropy"])["expected"],
                         Fraction(3268, 512))
        self.assertEqual(tree_eval(u, POLICIES["leader"])["expected"],
                         Fraction(3372, 512))
        self.assertEqual(tree_eval(u, POLICIES["row"])["expected"],
                         Fraction(3696, 512))
        # challenger-first is the worst adaptive policy here
        self.assertGreater(tree_eval(u, POLICIES["challenger"])["expected"],
                           tree_eval(u, POLICIES["row"])["expected"])

    def test_random_tie_uncertifiable(self):
        u = Universe(3, 3, tie="random")
        ent = tree_eval(u, POLICIES["entropy"])
        self.assertEqual(ent["uncertified"], 212)
        self.assertEqual(optimal(u)[0], Fraction(4044, 512))

    def test_fixed_tie_direction_irrelevant(self):
        self.assertEqual(optimal(Universe(3, 3, tie="low"))[0],
                         optimal(Universe(3, 3, tie="high"))[0])


class TestRules(unittest.TestCase):
    def test_rule_optima(self):
        expected = {"passes": 3152, "product": 3420, "sqrt": 3136,
                    "additive": 3230, "nonmono": 2880, "antisupport": 3572}
        for rule, total in expected.items():
            self.assertEqual(optimal(Universe(3, 3, rule=rule))[0],
                             Fraction(total, 512), rule)

    def test_naive_pass_bounds_unsound_off_passes_rule(self):
        self.assertEqual(naive_bound_errors(Universe(3, 3, cert="winner"))[0],
                         0)
        for rule, wrong in [("product", 39), ("sqrt", 12),
                            ("additive", 42), ("nonmono", 108),
                            ("antisupport", 75)]:
            u = Universe(3, 3, rule=rule, cert="winner")
            self.assertEqual(naive_bound_errors(u)[0], wrong, rule)

    def test_candidate_bounds_sound_but_loose_under_coupling(self):
        # Support coupling: independent per-candidate bounds stop much
        # later than exact certification; no coupling, no gap.
        for rule in ("passes", "nonmono"):
            u = Universe(3, 3, rule=rule, cert="winner")
            exact = tree_eval(u, POLICIES["entropy"])["expected"]
            cand = tree_eval(u, POLICIES["entropy"],
                             stop=candidate_bound_stop)["expected"]
            self.assertEqual(exact, cand, rule)
        u = Universe(3, 3, rule="sqrt", cert="winner")
        exact = tree_eval(u, POLICIES["entropy"])["expected"]
        cand = tree_eval(u, POLICIES["entropy"],
                         stop=candidate_bound_stop)["expected"]
        self.assertGreater(cand - exact, Fraction(1))

    def test_passes_bound_stop_matches_exact_on_passes(self):
        u = Universe(3, 3)
        self.assertEqual(
            tree_eval(u, POLICIES["row"], stop=passes_bound_stop)["expected"],
            tree_eval(u, POLICIES["row"])["expected"])


class TestCertificates(unittest.TestCase):
    def test_certificate_sizes(self):
        sizes = certificate_sizes(Universe(3, 3, cert="winner"))
        self.assertEqual(dict(sizes), {3: 64, 4: 203, 5: 181, 6: 61, 7: 3})
        sizes = certificate_sizes(Universe(3, 3, cert="record"))
        self.assertEqual(dict(sizes),
                         {3: 64, 4: 56, 5: 196, 6: 84, 7: 96, 8: 12, 9: 4})

    def test_certificate_lower_bounds_adaptive(self):
        u = Universe(3, 3)
        sizes = certificate_sizes(u)
        avg = Fraction(sum(k * v for k, v in sizes.items()), u.N)
        self.assertLess(avg, optimal(u)[0])


class TestPriorsCostsBatchBudget(unittest.TestCase):
    def test_prior_extremes(self):
        u = Universe(3, 3)
        hi = optimal(u, weights=prior_weights(u, Fraction(9, 10)))[0]
        lo = optimal(u, weights=prior_weights(u, Fraction(1, 10)))[0]
        mid = optimal(u)[0]
        self.assertLess(hi, mid)
        self.assertLess(mid, lo)

    def test_score_weights_help_then_saturate(self):
        a = optimal(Universe(3, 3, weights=[1, 1, 1]))[0]
        b = optimal(Universe(3, 3, weights=[4, 2, 1]))[0]
        c = optimal(Universe(3, 3, weights=[8, 4, 2]))[0]
        self.assertLess(b, a)
        self.assertEqual(b, c)

    def test_query_costs(self):
        u = Universe(3, 3)
        opt, _ = optimal(u, costs=[1, 4, 16])
        ent = tree_eval(u, POLICIES["entropy"], costs=[1, 4, 16])["expected"]
        self.assertLess(opt, ent)
        self.assertLess(ent, 63)

    def test_batch_tradeoff(self):
        u = Universe(4, 3)
        q1, r1 = batch_eval(u, 1)
        q2, r2 = batch_eval(u, 2)
        q12, r12 = batch_eval(u, 12)
        self.assertEqual((q12, r12), (Fraction(12), Fraction(1)))
        self.assertLess(q1, q2)          # batching wastes queries
        self.assertLess(r2, r1)          # but saves rounds
        self.assertEqual(q2, Fraction(35648, 4096))

    def test_budget_error(self):
        u = Universe(3, 3)
        uncert, err = budget_error(u, 6)
        self.assertEqual(uncert, Fraction(272, 512))
        self.assertEqual(err, Fraction(99, 512))
        self.assertEqual(budget_error(u, 9), (Fraction(0), Fraction(0)))

    def test_correlation_helps(self):
        u = Universe(3, 3)
        dup = subset_mask(u, lambda x, r: r[1] == r[0])
        e_dup = tree_eval(u, POLICIES["entropy"], S0=dup)["expected"]
        e_ind = tree_eval(u, POLICIES["entropy"])["expected"]
        self.assertEqual(e_dup, Fraction(318, 64))
        self.assertLess(e_dup, e_ind)
        same = subset_mask(u, lambda x, r: r[0] == r[1] == r[2])
        self.assertEqual(tree_eval(u, POLICIES["entropy"],
                                   S0=same)["expected"], Fraction(3))


class TestFlaky(unittest.TestCase):
    def test_flaky_wrong(self):
        self.assertEqual(flaky_wrong(5, 5, Fraction(0)), Fraction(0))
        self.assertGreater(flaky_wrong(5, 1, Fraction(1, 10)),
                           flaky_wrong(5, 3, Fraction(1, 10)))
        self.assertAlmostEqual(float(flaky_wrong(5, 1, Fraction(1, 10))),
                               0.0797, places=3)
        # record is far more fragile than the winner
        self.assertGreater(1 - (1 - Fraction(1, 10)) ** 5,
                           flaky_wrong(5, 1, Fraction(1, 10)))


if __name__ == "__main__":
    unittest.main()
