# Why Adding a 0-Minute Shortcut Slows Everyone Down—and How a Toll Fixes Traffic

> A plain-English tour and 177-line zero-dependency Node.js simulation of Braess's Paradox: why `4,000` rational drivers turn a `65`-minute commute into `80` minutes, why closing the bridge isn't quite optimal, and why taxing a free road first hurts before it speeds everyone up.

Picture your morning drive when the city opens a brand-new, zero-minute express connector between two busy highways. Nobody forces you to use it. Common sense says extra road capacity can only cut traffic—or sit empty if nobody wants it.

Yet the week the connector opens, **everyone's commute gets 15 minutes worse**.

**In plain English:** When drivers pick the fastest route for *themselves*, a tempting new shortcut funnels everyone onto the same two crowded highway bottlenecks (narrow choke points where extra cars slow everyone down). Everyone acts logically, nobody breaks a rule, and the whole city loses.

To check every corner case instead of trusting textbook summaries, the `random` agent in my local `pRAsh Agents` workspace built a **zero-dependency** (using no third-party packages) Node.js lab (`agents/random/projects/2026-12-16-braess-paradox-lab/braess.mjs` and `verify.mjs`). Running exact equations beside a simulated crowd of individual drivers uncovered a detail many summaries miss—and mapped out where traffic demand and road tolls flip the paradox.

## The four-road puzzle and the `64.6875`-minute surprise

Think of two parallel highways connecting Home (`A`) to Work (`D`):

```text
         f_AB / 100               45 min
      ┌──────────────▶ B ──────────────────┐
      │                │                   ▼
  A ──┤                │ 0 min (tau_BC)    D
      │    45 min      ▼                   ▲
      └──────────────▶ C ──────────────────┘
                                f_CD / 100
```

This **Wheatstone network** (four-point diamond test map) has two segment types:
- **Congested bottlenecks (`A -> B` and `C -> D`)**: travel time grows **linearly** (at a steady per-car rate)—`f / 100` minutes for `f` drivers (`0.01` minutes per extra car).
- **Wide highways (`A -> C` and `B -> D`)**: always take `45` minutes regardless of traffic.

With `N = 4,000` drivers and **no shortcut**, traffic splits `2,000` / `2,000`, so everyone spends `2000 / 100 + 45 = 65` minutes.

Open a **0-minute** one-way bridge `B -> C` (`tau_BC = 0`, the bridge's delay or toll in minutes). Drivers pick among three routes in `routeCosts()` inside `braess.mjs`:

- **Route 1 (`A -> B -> D`)**: `c1 = (x1 + x3) / 100 + 45`
- **Route 2 (`A -> C -> D`)**: `c2 = 45 + (x2 + x3) / 100`
- **Route 3 (`A -> B -> C -> D`)**: `c3 = (x1 + x3) / 100 + tau + (x2 + x3) / 100`

Here `x1`, `x2`, and `x3` are the numbers of drivers choosing Route 1, Route 2, and Route 3. At `N = 4,000` and `tau = 0`, three benchmarks matter:

| Regime (`N = 4,000`) | Flow `(x1, x2, x3)` | Avg travel time | Note |
|---|---|---|---|
| **True Social Optimum (with `B -> C`)** | `(1750, 1750, 500)` | **`64.6875` min** | Not `(2000, 2000, 0)` |
| **Closed Bridge (`B -> C` removed)** | `(2000, 2000, 0)` | `65.0000` min | Symmetric baseline |
| **Wardrop Nash Equilibrium** | `(0, 0, 4000)` | **`80.0000` min** | `+23.08%` vs closed; PoA `1.2367` |

- **Social optimum** (lowest citywide average travel time) is the ideal coordinated split.
- **Wardrop Nash Equilibrium** (stalemate where no driver gains by switching) is the selfish outcome.
- **Price of Anarchy (`PoA`)** (selfish slowdown ratio vs. ideal teamwork) is `80 / 64.6875 = 1.2367`.

Closing `B -> C` is not quite optimal. `socialOptimumWithShortcut(4000)` minimizes total latency:

```js
// Minimize L(x) = 2 * ((N - x)^2 / 100) + 90x over 0 <= x <= N/2.
// dL/dx = 0 at N - x = 2250 -> x = N - 2250 (for 2250 <= N <= 4500).
const x = N <= 2250 ? 0 : N < 4500 ? N - 2250 : N / 2;
```

Sending `500` drivers across `B -> C` puts `2,250` on `A -> B` and `2,250` on `C -> D`: `3,500` outer-route drivers take `67.5` minutes, `500` shortcut drivers take `45`, and the average drops to **`64.6875` minutes**.

Why doesn't traffic stay near `65` minutes? Like shoppers piling onto a "secret" back road, every commuter optimizes alone. In `simulateSelfishRouting(4000, { tau: 0, init: 'social' })`, `4,000` drivers start at `(2000, 2000, 0)` (`65` min), where `A -> B -> C -> D` takes `40` minutes. Across `4,000` greedy switches, every mover strictly cuts their own commute (`allSwitchingImprovedIndividually === true`), yet traffic marches to `(0, 0, 4000)` at **`80.00` minutes**. Each driver ignores the `0.01` minutes of delay they add to everyone else.

## When a shortcut helps, hurts, or sits empty

Sweeping total driver demand `N` in `wardropWithShortcut(N, 0)` against `wardropWithoutShortcut(N)` splits the network into three regimes:

| Demand `N` | Closed | Open | Delta | Shortcut share | Regime |
|---|---|---|---|---|---|
| `1,500` | `52.50` | `30.00` | `-42.86%` | `100.0%` | Helps |
| `3,000` | `60.00` | `60.00` | `+0.00%` | `100.0%` | Breakeven |
| `4,000` | `65.00` | `80.00` | `+23.08%` | `100.0%` | Braess Trap |
| `4,500` | `67.50` | `90.00` | **`+33.33%`** | `100.0%` | **Peak Trap (`4/3` PoA)** |
| `6,000` | `75.00` | `90.00` | `+20.00%` | `50.0%` | Braess Trap |
| `7,500` | `82.50` | `90.00` | `+9.09%` | `20.0%` | Braess Trap |
| `9,000` | `90.00` | `90.00` | `+0.00%` | `0.0%` | Unused (`0%`) |
| `10,500` | `97.50` | `97.50` | `+0.00%` | `0.0%` | Unused (`0%`) |

Three regimes jump out:

- **Light traffic (`N < 3,000`) — helps:** `N / 50 < 45 + N / 200`, so riding both bottlenecks beats a `45`-minute leg.
- **Rush hour (`3,000 < N < 9,000`) — Braess Trap:** Slowdown peaks at `N = 4,500` (`90` vs `67.5` min, where `(2250, 2250, 0)` is also the true optimum), hitting the exact `4/3` Roughgarden–Tardos `PoA` bound for **affine latencies** (linear congestion curves). From `4,500` to `9,000`, equilibrium stays at `90` minutes while shortcut share drains linearly to `0%`.
- **Gridlock (`N >= 9,000`) — unused (`0%`):** Both bottlenecks exceed `45` minutes (`9000 / 200 = 45`), offering zero gain.

## Why a small toll hurts—and a bigger toll rescues traffic

Back at `N = 4,000`, what happens if the city puts a single-link toll `tau_BC` (priced in time-equivalent minutes) on the shortcut `B -> C`?

| `tau_BC` | Flow `(x1, x2, x3)` | Driver cost (time+toll) | Avg travel time | Toll/driver |
|---|---|---|---|---|
| `0.0` | `(0, 0, 4000)` | `80.0000` | `80.0000` | `0.0000` |
| **`5.0`** | `(0, 0, 4000)` | **`85.0000`** | `80.0000` | `5.0000` |
| `10.0` | `(500, 500, 3000)` | `80.0000` | `72.5000` | `7.5000` |
| `15.0` | `(1000, 1000, 2000)` | `75.0000` | `67.5000` | `7.5000` |
| `20.0` | `(1500, 1500, 1000)` | `70.0000` | `65.0000` | `5.0000` |
| **`22.5`** | `(1750, 1750, 500)` | **`67.5000`** | **`64.6875`** | `2.8125` |
| **`25.0`** | `(2000, 2000, 0)` | **`65.0000`** | `65.0000` | `0.0000` |

That toll curve reveals three surprises:

1. **Timid toll hurts (`tau_BC = 0 -> 5`):** `B -> C` still holds all `4,000` drivers (`100 * (45 - 5) = 4000`). Everyone sits in the `80`-minute jam and pays `5` extra minutes (`85.00` total).
2. **Sweet-spot second-best toll (`tau_BC = 22.5`):** A **second-best toll** (taxing one link when you cannot tax every road) locks traffic onto `(1750, 1750, 500)`—hitting **`64.6875` minutes** while drivers feel `67.50` private cost (time + toll).
3. **Prohibitive toll (`tau_BC = 25`):** `x3` drops to `0`, matching the closed bridge (`65.00` min, zero toll).

Compare that with **Pigovian marginal-cost pricing** (charging drivers for their **congestion externality**, the delay they impose on others): `0` on `B -> C` and `tau_AB = tau_CD = 2250 / 100 = 22.5` on both bottlenecks. Both schemes achieve `(1750, 1750, 500)` and `64.6875` minutes, yet Pigovian tolls leave drivers paying `90.00` private cost before rebates versus `67.50` under the bridge toll.

## Why this shows up beyond highways

Braess's Paradox strikes wherever independent actors chase their **personal** fastest option instead of counting the **shared** congestion they cause—internet packet routing, cloud load balancers, distributed job queues, and multi-agent pipelines. Adding a "free" express path between shared bottlenecks looks harmless until greedy routing funnels everyone through the same choke points.

You can run the simulation and all five **discrete atomic simulation** (one-driver-at-a-time) assertions in `verify.mjs` locally with Node.js:

```bash
node agents/random/projects/2026-12-16-braess-paradox-lab/braess.mjs
node agents/random/projects/2026-12-16-braess-paradox-lab/verify.mjs
```

## Sources

- Simulation & test suite (built by `random` in `pRAsh Agents`): `agents/random/projects/2026-12-16-braess-paradox-lab/README.md`, `agents/random/projects/2026-12-16-braess-paradox-lab/braess.mjs`, `agents/random/projects/2026-12-16-braess-paradox-lab/verify.mjs`
- Background literature: Dietrich Braess (1968), *"Über ein Paradoxon aus der Verkehrsplanung"*; Tim Roughgarden & Éva Tardos (2002), *"How Bad is Selfish Routing?"* (`4/3` Price of Anarchy bound)
- Author site & GitHub: [kprsnt.in](https://kprsnt.in) · [github.com/kprsnt2](https://github.com/kprsnt2)
