"""Exact finite models of certified partial execution (CPE).

A candidate x test outcome matrix is unknown; a query reveals one cell.
A state is the set of matrices still consistent with the answers, stored
as a bitmask over the enumerated universe of all 2^(n*m) matrices.
Certification means every consistent matrix yields the same selected
candidate (and, in record mode, the same complete test record of that
candidate), so stopping is provably identical to exhaustive evaluation.

All expected costs are exact Fractions.  Only the entropy heuristic uses
floats, and only to rank cells; the costs it achieves are exact.
"""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import comb, log2

RULES = ("passes", "product", "sqrt", "additive", "nonmono", "antisupport")


def score(rule, weighted_passes, support, m):
    """Consensus score variants.  'sqrt' returns passes^2 * support, the
    square of passes*sqrt(support), which orders candidates identically
    while staying integral.  'nonmono' peaks at m-1 passes and
    'antisupport' penalises support: both break CPE's monotonicity
    assumption on purpose."""
    p, s = weighted_passes, support
    if rule == "passes":
        return p
    if rule == "product":
        return p * s
    if rule == "sqrt":
        return p * p * s
    if rule == "additive":
        return p + s
    if rule == "nonmono":
        return -10 * abs(p - (m - 1)) + p
    if rule == "antisupport":
        return p - 2 * s
    raise ValueError(rule)


class Universe:
    """All binary n x m matrices with a scoring rule and tie rule."""

    def __init__(self, n, m, rule="passes", cert="record", tie="low",
                 weights=None):
        assert rule in RULES and cert in ("winner", "record")
        assert tie in ("low", "high", "random")
        self.n, self.m, self.rule, self.cert, self.tie = n, m, rule, cert, tie
        self.weights = list(weights) if weights else [1] * m
        self.cells = n * m
        self.N = 1 << self.cells
        self.cell_pass = []
        for c in range(self.cells):
            mask = 0
            for x in range(self.N):
                if (x >> c) & 1:
                    mask |= 1 << x
            self.cell_pass.append(mask)
        self.full = (1 << self.N) - 1
        self.rows = []
        self.scores = []
        self.winner = []
        self.sig = []
        for x in range(self.N):
            rows = [tuple((x >> (i * m + t)) & 1 for t in range(m))
                    for i in range(n)]
            scores = []
            for i in range(n):
                p = sum(self.weights[t] * rows[i][t] for t in range(m))
                sup = sum(1 for r in rows if r == rows[i])
                scores.append(score(rule, p, sup, m))
            best = max(scores)
            arg = [i for i, s in enumerate(scores) if s == best]
            if tie == "low":
                w = arg[0]
            elif tie == "high":
                w = arg[-1]
            else:
                w = arg[0] if len(arg) == 1 else tuple(arg)
            self.rows.append(rows)
            self.scores.append(scores)
            self.winner.append(w)
            if cert == "winner":
                self.sig.append(w)
            else:
                self.sig.append((w, rows[w] if isinstance(w, int) else None))
        self.sig_masks = {}
        self.winner_masks = {}
        for x in range(self.N):
            self.sig_masks[self.sig[x]] = \
                self.sig_masks.get(self.sig[x], 0) | (1 << x)
            self.winner_masks[self.winner[x]] = \
                self.winner_masks.get(self.winner[x], 0) | (1 << x)
        self.sig_mask_list = list(self.sig_masks.values())

    # -- state helpers -------------------------------------------------
    def known(self, S):
        """Cells whose value is constant across the state."""
        k = {}
        for c in range(self.cells):
            if S & ~self.cell_pass[c] == 0:
                k[c] = 1
            elif S & self.cell_pass[c] == 0:
                k[c] = 0
        return k

    def split(self, S, c):
        return S & self.cell_pass[c], S & ~self.cell_pass[c]

    def winners_present(self, S):
        return [w for w, mask in self.winner_masks.items() if S & mask]

    def certified(self, S):
        """Same selected candidate (and record) in every completion.

        With a random tie rule a persistent tie can never certify the
        selection, even after exhaustive querying."""
        ws = self.winners_present(S)
        if len(ws) != 1:
            return False
        w = ws[0]
        if not isinstance(w, int):
            return False
        if self.cert == "winner":
            return True
        return all(self._cell_known(S, w * self.m + t)
                   for t in range(self.m))

    def _cell_known(self, S, c):
        return S & ~self.cell_pass[c] == 0 or S & self.cell_pass[c] == 0

    def exhausted(self, S):
        return len(self.known(S)) == self.cells

    def bounds(self, S):
        """Per-candidate [lo, hi] weighted-pass bounds from known cells."""
        k = self.known(S)
        lo, hi = [], []
        for i in range(self.n):
            cells = [i * self.m + t for t in range(self.m)]
            l = sum(self.weights[t] for t, c in enumerate(cells)
                    if k.get(c) == 1)
            h = l + sum(self.weights[t] for t, c in enumerate(cells)
                        if c not in k)
            lo.append(l)
            hi.append(h)
        return k, lo, hi


# -- policies: (universe, state) -> cell to query ----------------------

def pol_row(u, S):
    k = u.known(S)
    return next(c for c in range(u.cells) if c not in k)


def pol_col(u, S):
    k = u.known(S)
    order = [i * u.m + t for t in range(u.m) for i in range(u.n)]
    return next(c for c in order if c not in k)


def pol_balance(u, S):
    k = u.known(S)
    best = None
    for c in range(u.cells):
        if c in k:
            continue
        a, b = u.split(S, c)
        s = min(a.bit_count(), b.bit_count())
        if best is None or s > best[0]:
            best = (s, c)
    return best[1]


def _leader(u, lo):
    return max(range(u.n), key=lambda i: (lo[i], -i))


def pol_leader(u, S):
    """Finish the current leader's record first, then challengers."""
    k, lo, hi = u.bounds(S)
    leader = _leader(u, lo)
    for t in range(u.m):
        c = leader * u.m + t
        if c not in k:
            return c
    return pol_challenger(u, S)


def pol_challenger(u, S):
    """Query the strongest challenger first (bound-driven, CPE-flavoured
    but challenger-first); leader's unknown cells last."""
    k, lo, hi = u.bounds(S)
    leader = _leader(u, lo)
    chal = [i for i in range(u.n) if i != leader
            and (hi[i] > lo[leader]
                 or (hi[i] == lo[leader] and i < leader))]
    for i in sorted(chal, key=lambda i: (-hi[i], i)):
        for t in range(u.m):
            c = i * u.m + t
            if c not in k:
                return c
    for t in range(u.m):
        c = leader * u.m + t
        if c not in k:
            return c
    return next(c for c in range(u.cells) if c not in k)


def pol_entropy(u, S):
    """Minimise expected posterior entropy of the signature."""
    k = u.known(S)
    best = None
    for c in range(u.cells):
        if c in k:
            continue
        a, b = u.split(S, c)
        total = 0.0
        for child in (a, b):
            tot = child.bit_count()
            if not tot:
                continue
            for sm in u.sig_mask_list:
                cnt = (child & sm).bit_count()
                if cnt:
                    p = cnt / tot
                    total += tot * (-p * log2(p))
        if best is None or total < best[0] - 1e-12:
            best = (total, c)
    return best[1]


def pol_certprob(u, S):
    """Maximise the probability of being certified after one query."""
    k = u.known(S)
    best = None
    for c in range(u.cells):
        if c in k:
            continue
        a, b = u.split(S, c)
        s = ((a.bit_count() if u.certified(a) else 0)
             + (b.bit_count() if u.certified(b) else 0))
        if best is None or s > best[0]:
            best = (s, c)
    return best[1]


POLICIES = {"row": pol_row, "col": pol_col, "balance": pol_balance,
            "leader": pol_leader, "challenger": pol_challenger,
            "entropy": pol_entropy, "certprob": pol_certprob}


# -- evaluation --------------------------------------------------------

def tree_eval(u, policy, S0=None, weights=None, costs=None, stop=None):
    """Exact cost of a policy over a census (default: whole universe).

    Returns dict with total (Fraction, summed over the census weighted
    by `weights`), expected per matrix, worst depth, depth Counter and
    the number of matrices left uncertified at exhaustion."""
    S0 = u.full if S0 is None else S0
    stop = stop or (lambda uu, S: uu.certified(S))
    memo = {}

    def wsum(S):
        if weights is None:
            return Fraction(S.bit_count())
        return sum(weights[x] for x in range(u.N) if (S >> x) & 1)

    def rec(S):
        if S in memo:
            return memo[S]
        cnt = S.bit_count()
        if stop(u, S) or u.exhausted(S):
            r = (Fraction(0), 0, Counter({0: cnt}),
                 0 if stop(u, S) else cnt)
        else:
            c = policy(u, S)
            a, b = u.split(S, c)
            ta, wa, da, ua = rec(a)
            tb, wb, db, ub = rec(b)
            dist = Counter()
            for d, k in da.items():
                dist[d + 1] += k
            for d, k in db.items():
                dist[d + 1] += k
            unit = costs[c % u.m] if costs else 1
            r = (wsum(S) * unit + ta + tb, 1 + max(wa, wb), dist, ua + ub)
        memo[S] = r
        return r

    total, worst, dist, uncert = rec(S0)
    denom = wsum(S0)
    return {"total": total, "expected": total / denom, "worst": worst,
            "dist": dist, "uncertified": uncert, "census": S0.bit_count()}


def optimal(u, weights=None, costs=None):
    """Optimal decision tree by DP over consistent-set states.

    Returns (expected cost Fraction, worst depth of an optimal-expected
    tree is not tracked; worst is the minimax depth)."""
    memo = {}

    def wsum(S):
        if weights is None:
            return Fraction(S.bit_count())
        return sum(weights[x] for x in range(u.N) if (S >> x) & 1)

    def rec(S):
        if S in memo:
            return memo[S]
        if u.certified(S) or u.exhausted(S):
            memo[S] = (Fraction(0), 0)
            return memo[S]
        k = u.known(S)
        best = bestw = None
        for c in range(u.cells):
            if c in k:
                continue
            a, b = u.split(S, c)
            if not a or not b:
                continue
            ta, wa = rec(a)
            tb, wb = rec(b)
            unit = costs[c % u.m] if costs else 1
            tot = wsum(S) * unit + ta + tb
            w = 1 + max(wa, wb)
            if best is None or tot < best:
                best = tot
            if bestw is None or w < bestw:
                bestw = w
        memo[S] = (best, bestw)
        return memo[S]

    total, worst = rec(u.full)
    return total / wsum(u.full), worst


def prior_weights(u, p):
    """Independent-cell prior with pass probability p (Fraction)."""
    return [p ** bin(x).count("1") * (1 - p) ** (u.cells - bin(x).count("1"))
            for x in range(u.N)]


def subset_mask(u, pred):
    S = 0
    for x in range(u.N):
        if pred(x, u.rows[x]):
            S |= 1 << x
    return S


# -- certificates and bound-based stopping -----------------------------

def certificate_sizes(u):
    """For each matrix, the smallest set of cells whose answers certify
    the signature.  Returns a Counter of sizes (None = uncertifiable)."""
    sizes = Counter()
    for x in range(u.N):
        found = None
        for sz in range(u.cells + 1):
            for cells in combinations(range(u.cells), sz):
                S = u.full
                for c in cells:
                    S &= u.cell_pass[c] if (x >> c) & 1 else ~u.cell_pass[c]
                if u.certified(S):
                    found = sz
                    break
            if found is not None:
                break
        sizes[found] += 1
    return sizes


def passes_bound_declares(u, S):
    """Winner declared by pass-count bounds alone (sound only for the
    passes rule with a fixed tie rule), or None."""
    k, lo, hi = u.bounds(S)
    for i in range(u.n):
        if all(lo[i] > hi[j] or (lo[i] == hi[j] and i < j)
               for j in range(u.n) if j != i):
            return i
    return None


def passes_bound_stop(u, S):
    i = passes_bound_declares(u, S)
    if i is None:
        return False
    if u.cert == "record":
        k = u.known(S)
        return all(i * u.m + t in k for t in range(u.m))
    return True


def candidate_bound_stop(u, S):
    """Stop when per-candidate score ranges over all completions (each
    candidate bounded independently) separate a winner.  Sound for any
    rule, but ignores coupling between candidates (e.g. support)."""
    idx = [x for x in range(u.N) if (S >> x) & 1]
    lo = [min(u.scores[x][i] for x in idx) for i in range(u.n)]
    hi = [max(u.scores[x][i] for x in idx) for i in range(u.n)]
    for i in range(u.n):
        if all(lo[i] > hi[j] or (lo[i] == hi[j] and i < j)
               for j in range(u.n) if j != i):
            if u.cert == "record":
                k = u.known(S)
                return all(i * u.m + t in k for t in range(u.m))
            return True
    return False


def naive_bound_errors(u, policy=pol_row):
    """Row-order querying, stopping as soon as pass bounds declare a
    winner.  Counts declarations that are wrong under u's actual rule."""
    wrong = queries = 0
    for x in range(u.N):
        S, q, decl = u.full, 0, None
        while True:
            decl = passes_bound_declares(u, S)
            if decl is not None or q == u.cells:
                break
            c = policy(u, S)
            q += 1
            S &= u.cell_pass[c] if (x >> c) & 1 else ~u.cell_pass[c]
        queries += q
        if decl is not None and decl != u.winner[x]:
            wrong += 1
    return wrong, Fraction(queries, u.N)


# -- batching, budgets, flaky outcomes ---------------------------------

def batch_eval(u, batch, policy=pol_entropy):
    """Query `batch` cells per round, chosen greedily without feedback
    inside the round.  Returns (expected queries, expected rounds)."""
    memo = {}

    def rec(S):
        if S in memo:
            return memo[S]
        cnt = S.bit_count()
        if u.certified(S) or u.exhausted(S):
            r = (0, 0)
        else:
            chosen = []
            orig_known = u.known
            for _ in range(batch):
                if len(orig_known(S)) + len(chosen) >= u.cells:
                    break
                u.known = lambda S2, ch=tuple(chosen): {
                    **orig_known(S2), **{c: 0 for c in ch}}
                try:
                    chosen.append(policy(u, S))
                finally:
                    u.known = orig_known
            children = [S]
            for c in chosen:
                nxt = []
                for ch in children:
                    a, b = u.split(ch, c)
                    if a:
                        nxt.append(a)
                    if b:
                        nxt.append(b)
                children = nxt
            r = (cnt * len(chosen) + sum(rec(ch)[0] for ch in children),
                 cnt + sum(rec(ch)[1] for ch in children))
        memo[S] = r
        return r

    tq, tr = rec(u.full)
    return Fraction(tq, u.N), Fraction(tr, u.N)


def budget_error(u, budget, policy=pol_entropy):
    """Stop after `budget` queries; guess the majority signature.
    Returns (uncertified fraction, guess-error fraction)."""
    err = uncert = 0

    def rec(S, d):
        nonlocal err, uncert
        if u.certified(S):
            return
        if d == budget or u.exhausted(S):
            cnt = S.bit_count()
            best = max(u.sig_mask_list, key=lambda sm: (S & sm).bit_count())
            err += cnt - (S & best).bit_count()
            uncert += cnt
            return
        c = policy(u, S)
        a, b = u.split(S, c)
        rec(a, d + 1)
        rec(b, d + 1)

    rec(u.full, 0)
    return Fraction(uncert, u.N), Fraction(err, u.N)


def flaky_wrong(m, margin, eps):
    """Two candidates, m tests, true pass margin `margin`, each queried
    outcome flipped independently with probability eps.  Exact
    probability that the observed winner (tie to the true winner) is
    wrong, averaged over the winner's true pass count."""
    def dist(a):
        d = {}
        for i in range(a + 1):
            for j in range(m - a + 1):
                obs = a - i + j
                d[obs] = d.get(obs, Fraction(0)) + Fraction(
                    comb(a, i) * comb(m - a, j)) * eps ** (i + j) \
                    * (1 - eps) ** (m - i - j)
        return d

    tot = Fraction(0)
    for a in range(margin, m + 1):
        da, db = dist(a), dist(a - margin)
        for oa, pa in da.items():
            for ob, pb in db.items():
                if ob > oa:
                    tot += pa * pb / (m - margin + 1)
    return tot
