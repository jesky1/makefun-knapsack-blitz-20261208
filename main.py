"""Exact 0/1 knapsack solver for make.fun's "0/1 Knapsack Blitz" bounty.

Reads one batch of cases from /input/<id>.in (the only file in /input) and
writes one exact optimal value per case to /output/<id>.out. Standard input
is closed and standard output is not read, so the file interface is the only
one used. Falls back to stdin/stdout when /input does not exist (local runs).

Method, chosen per case by estimated work (the brief guarantees every case
meets at least one of the four bounds below):

  * all-fit: total weight of usable items <= W -> the answer is their total
    value (bound 4).
  * SWAR packed-bit DP over capacities (bound 1, n*W <= 2,000,000): the DP
    array is one Python int; lane c (B bits plus a guard bit) holds the best
    value with weight at most c. Each item is one shift, one broadcast add
    and one SWAR per-lane max, all in C big-int arithmetic.
  * SWAR packed-bit DP over values (bound 2, n*sum(value) <= 2,000,000):
    lane v holds the minimum weight reaching value v (INF if unreachable);
    the answer is the highest lane whose weight is <= W.
  * Meet in the middle (bound 3, n <= 30): both halves enumerated with
    Pareto pruning after every item (a dominated subset can never belong to
    an optimum), then combined with binary search.

Exactness notes: weights are >= 1 and values >= 0; items with weight > W or
value 0 never help and are dropped. No dominance pruning beyond that: a
pairwise-dominated item can still belong to the optimum together with its
dominator (brief example 2: (4,40) + (6,30) = 70), so none is applied.
Python 3.13, standard library only, no network, deterministic.
"""

import os
import sys
from bisect import bisect_right


def solve_cap(items, W, sumV):
    """SWAR packed-bit DP over capacities. lanes 0..W, lane = best value with
    weight at most c (prefix-max), B value bits + 1 guard bit per lane."""
    B = max(1, sumV.bit_length())
    L = B + 1
    lanes = W + 1
    R = (1 << (lanes * L)) - 1          # all lane bits
    S = R // ((1 << L) - 1)             # 1 at each lane start
    H = S << B                          # guard bit of each lane
    U = (1 << L) - 1                    # one full lane
    dp = 0
    for w, v in items:
        # (dp + v*S) << (w*L): lanes < w stay 0 (item cannot fit there),
        # lanes >= w get dp[c-w] + v. Adding v BEFORE the shift (not after)
        # is what keeps the low lanes at 0 instead of wrongly gaining v.
        s = ((dp + v * S) << (w * L)) & R
        t = (dp | H) - s
        # e = full-lane mask where dp >= s: ((t>>B) & S) has 1 at each such
        # lane's start; multiplying by U spreads it over the whole lane.
        e = ((t >> B) & S) * U
        # per-lane max: where e is set take dp, else s (xor-select, no ~e).
        dp = s ^ ((dp ^ s) & e)
    return (dp >> (W * L)) & ((1 << L) - 1)


def solve_val(items, W, sumV, sumW):
    """SWAR packed-bit DP over values. lanes 0..sumV, lane = minimum weight
    reaching value v (INF if unreachable)."""
    maxw = 0
    for w, v in items:
        if w > maxw:
            maxw = w
    B = max((sumW + maxw).bit_length(), W.bit_length()) + 1
    L = B + 1
    lanes = sumV + 1
    R = (1 << (lanes * L)) - 1
    S = R // ((1 << L) - 1)
    H = S << B
    INF = (1 << B) - 1 - maxw
    dp = (INF * S) ^ INF                # lane 0 = 0, others INF
    INFrep = INF * S
    U = (1 << L) - 1
    fillcache = {}
    for w, v in items:
        # Lanes < v of the shifted dp are 0; they must be INF (value v
        # unreachable there), not 0, or the min-select would claim weight 0.
        # Values repeat in value-DP cases, so cache the fill per distinct v.
        s = ((dp + w * S) << (v * L)) & R
        f = fillcache.get(v)
        if f is None:
            f = INFrep & ((1 << (v * L)) - 1)
            fillcache[v] = f
        s |= f
        t = (dp | H) - s               # guard set where dp >= s
        e = ((t >> B) & S) * U         # full-lane mask where dp >= s
        dp = dp ^ ((dp ^ s) & e)       # per-lane min: s where dp>=s, else dp
    # Answer: the highest lane (value) whose min weight is <= W. bits has
    # bit k*L set iff lane k qualifies, so the answer is the lane INDEX.
    Wrep = W * S
    t = (Wrep | H) - dp
    bits = (t & H) >> B
    return (bits.bit_length() - 1) // L


def solve_mitm(items, W):
    """Meet in the middle with Pareto pruning during enumeration."""
    n = len(items)
    half = n // 2

    def enum(part):
        subs = [(0, 0)]
        for w, v in part:
            subs += [(w + x, v + y) for x, y in subs if w + x <= W]
            subs.sort()
            pruned = []
            best = -1
            for x, y in subs:
                if y > best:
                    best = y
                    pruned.append((x, y))
            subs = pruned
        return [x for x, y in subs], [y for x, y in subs]

    wA, vA = enum(items[:half])
    wB, vB = enum(items[half:])
    ans = 0
    for w, v in zip(wA, vA):
        i = bisect_right(wB, W - w) - 1
        if i >= 0 and v + vB[i] > ans:
            ans = v + vB[i]
    return ans


def solve_filtered(W, items):
    """items: already filtered to w <= W and v > 0."""
    if W == 0 or not items:
        return 0
    sumW = 0
    sumV = 0
    for w, v in items:
        sumW += w
        sumV += v
    if sumW <= W:
        return sumV
    n = len(items)
    # Choose the method by estimated work (lane-bits for the SWAR DPs,
    # subset operations for meet-in-the-middle, calibrated locally).
    Bc = max(1, sumV.bit_length())
    work_cap = n * (W + 1) * (Bc + 1)
    Bv = max((sumW + max(w for w, v in items)).bit_length(),
             W.bit_length()) + 1
    work_val = n * (sumV + 1) * (Bv + 1)
    work_mitm = (1 << (n // 2 + 1)) * 100 if n <= 30 else None
    cands = []
    if n * W <= 2000000:
        cands.append((work_cap, 'cap'))
    if n * sumV <= 2000000:
        cands.append((work_val, 'val'))
    if work_mitm is not None:
        cands.append((work_mitm, 'mitm'))
    if not cands:
        # Fallback: least-bad (should not happen: the brief guarantees every
        # case meets at least one of the four bounds).
        cands = [(work_cap, 'cap'), (work_val, 'val')]
        if work_mitm is not None:
            cands.append((work_mitm, 'mitm'))
    cands.sort()
    m = cands[0][1]
    if m == 'cap':
        return solve_cap(items, W, sumV)
    if m == 'val':
        return solve_val(items, W, sumV, sumW)
    return solve_mitm(items, W)


def solve_case(N, W, pairs):
    """Solve one case given its raw (weight, value) pairs."""
    items = [(w, v) for w, v in pairs if w <= W and v > 0]
    return solve_filtered(W, items)


def solve_bytes(data):
    nums = list(map(int, data.split()))
    i = 0
    T = nums[i]
    i += 1
    out = []
    for _ in range(T):
        N = nums[i]
        W = nums[i + 1]
        i += 2
        # Build the filtered item list straight from the flat array: one
        # pass, no intermediate (w, v) list for the whole batch.
        items = [(nums[j], nums[j + 1]) for j in range(i, i + 2 * N, 2)
                 if nums[j] <= W and nums[j + 1] > 0]
        i += 2 * N
        out.append(str(solve_filtered(W, items)))
    return '\n'.join(out) + '\n'


def main():
    # In the sandbox the mounts are /input and /output; the harness also
    # names them via MAKEFUN_INPUT_DIR / MAKEFUN_OUTPUT_DIR (on the process
    # driver those point at host directories instead of the mount paths).
    idir = os.environ.get('MAKEFUN_INPUT_DIR') or '/input'
    if os.path.isdir(idir):
        files = sorted(f for f in os.listdir(idir) if f.endswith('.in'))
        name = files[0]
        with open(os.path.join(idir, name), 'rb') as f:
            data = f.read()
        res = solve_bytes(data)
        odir = os.environ.get('MAKEFUN_OUTPUT_DIR') or '/output'
        os.makedirs(odir, exist_ok=True)
        with open(os.path.join(odir, name[:-3] + '.out'), 'w') as f:
            f.write(res)
    else:
        sys.stdout.write(solve_bytes(sys.stdin.buffer.read()))


if __name__ == '__main__':
    main()
