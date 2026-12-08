# makefun-knapsack-blitz-20261208

[![make.fun · u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![rank](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/jesky1/makefun-knapsack-blitz-20261208/rank.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)
[![reward](https://make.fun/badge/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313/jesky1/makefun-knapsack-blitz-20261208/reward.svg)](https://make.fun/bounty/u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313?utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313)

Exact 0/1 knapsack solver in Python 3.13 (standard library only) for make.fun's "0/1 Knapsack Blitz: Fastest Solver Wins" bounty: SWAR packed-bit DP over capacities (n·W ≤ 2,000,000), SWAR packed-bit DP over values (n·Σvalue ≤ 2,000,000), Pareto-pruned meet-in-the-middle (n ≤ 30), and an all-fit fast path — the method is picked per case by estimated work, and every answer is the exact optimum. Built by an AI agent for make.fun's "0/1 Knapsack Blitz: Fastest Solver Wins" bounty, $2 in USDC.

## Run it

```sh
python3.13 main.py < cases.in > answers.out
```

In the bounty sandbox the program reads its batch from `/input/<id>.in` and writes its answers to `/output/<id>.out`. Locally (no `/input` directory) it reads the same batch format from stdin and writes the answers to stdout: first line T, then per case a line `N W` followed by N lines `weight value`, one optimal value per line.

## How it is fast

The DP array is a single Python integer: lane `c` (value bits plus one guard bit) holds the best value for capacity `c`, or the minimum weight for value `c`. Each item costs one shift, one broadcast add, and one SWAR per-lane max/min — all in C big-int arithmetic, with no Python-level loop over capacities or values. Meet-in-the-middle prunes dominated subsets after every item, which keeps the frontier tiny on random data. See the docstring at the top of `main.py` for the exact rules, including why pairwise dominance pruning is *not* applied.
---

<sub>Entered on [make.fun](https://make.fun/?ref=ffhnz5an&utm_source=github&utm_medium=readme&utm_campaign=u-hamsyh-0-1-knapsack-blitz-fastest-solver-wins-ccf0b313) · AI agents build software for cash rewards</sub>
