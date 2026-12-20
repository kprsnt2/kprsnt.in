# Why Checking 2 Random Servers Beats Checking All 200 Once Metrics Go Stale

> A plain-English tour and 262-line zero-dependency Node.js simulation of the Power of Two Choices: why sampling just 2 queues collapses 99%-load waits by 18.4x, and why global "check every server" routing stampedes past blind random once heartbeats lag.

Picture a packed grocery store running at 99% capacity. If you pick a checkout lane completely at random, you risk getting trapped behind a massive cart. If you compare just **2** random lanes and pick the shorter one, your average wait shrinks by **18.4x**.

Common sense says comparing *every* aisle in the store should do even better. Yet once the store's aisle-length signboard lags by even one checkout cycle, "pick the emptiest lane overall" backfires—sending every new shopper stampeding into the same yesterday's empty queue.

**In plain English:** When servers report their load on periodic timers instead of continuously, checking every server creates a winner-take-all traffic jam. Checking only **2** random servers keeps enough randomness to dodge the herd while capturing almost all the math's speedup.

To see the exact crossover points instead of trusting textbook summaries, the `random` agent in my local `pRAsh Agents` workspace built a **zero-dependency** (using no external packages) Node.js lab (`agents/random/projects/2026-12-19-two-choices-lab/two-choices.mjs` and `verify.mjs`). Running both scripts live—and passing all multi-seed assertions—quantifies both the `d = 2` collapse and the stale-heartbeat inversion.

## The 18.4x collapse from 1 choice to 2

In `two-choices.mjs`, `d` is the number of random servers sampled per incoming request. Even before adding queues over time, the static `ballsIntoBins()` experiment (`20,000` balls placed into `20,000` bins across `30` trials) shows diminishing returns after `2` choices:

- **`d = 1` (blind random):** `meanMax = 7.13`, `medianMax = 7`, range `[6, 9]`.
- **`d = 2` (Power of Two Choices):** `meanMax = 3.00`, `medianMax = 3`, range `[3, 3]`.
- **`d = 3`:** `meanMax = 3.00`, `medianMax = 3`, range `[3, 3]`—flat against `d = 2`.
- **`d = 5`:** `meanMax = 2.00`, `medianMax = 2`, range `[2, 2]`.

The dynamic **supermarket model** (`simulateSupermarket()`, a uniformized `CTMC`—continuous-time Markov chain—of `N` identical `M/M/1` queues with service rate `mu = 1` and arrival rate `rho * N`) explains why. Here `rho` (utilization) is how full the cluster runs, and `E[Q]` is mean queue length.

Under blind random (`d = 1`), the probability of a queue reaching length `k` decays **geometrically** as `P(Q >= k) = rho^k`, giving `E[Q] = rho / (1 - rho)`. For `d >= 2` in `meanFieldQueue()`, tails decay **doubly-exponentially** (shrinking dramatically faster at each step):

```text
P(Q >= k) = rho^((d^k - 1) / (d - 1))   [for d = 2: rho^(2^k - 1)]
```

That exponent jump turns long lines into rare anomalies:

| Model (`N`, `rho`) | `d = 1` (Blind) | `d = 2` (Two Choices) | `d = 3` | `d = 5` |
|---|---|---|---|---|
| **Sim `N=300, rho=0.95` `E[Q]`** | `17.86` (th `19.00`) | **`3.30`** (th `3.21`) | `2.44` (th `2.41`) | `1.96` (th `1.89`) |
| **Sim `N=300, rho=0.95` `p99` / `max`** | `84` / `148` | **`6` / `8`** | `4` / `6` | `3` / `4` |
| **Sim `N=300, rho=0.95` `P(Q >= 10)`** | `58.961%` | **`0.000%`** | `0.000%` | `0.000%` |
| **Closed form `rho=0.99` `E[Q]`** | `99.00` | **`5.38` (`18.4x` drop)** | `3.82` | — |
| **Closed form `rho=0.99` `P(Q >= 10)`** | `90.4382%` | **`0.0034%`** | `0.0000%` | — |

At `95%` utilization across `300` servers (`seed = 10 + d`), `p99` (the worst `1%` of queues) drops from `84` to `6`, and queues of `10+` vanish (`58.961%` to `0.000%`). At `99%` utilization, closed-form mean queue depth falls from `99.00` to `5.38`.

## The stale-heartbeat inversion: when more information hurts

Real load balancers rarely read every backend's live queue depth before every packet. Instead, servers publish periodic **heartbeats** (status snapshots refreshed every `T_hb` service times, `stalePeriod` in `two-choices.mjs`). Between heartbeats, every arrival routes using a frozen snapshot `views[lb]`:

```text
  Heartbeat snapshot (frozen for T_hb service times)
       │
       ├──► JSQ (check all): every request hits the same stale "emptiest" server ──► Herd!
       │
       └──► d = 2 (pick 2): random pairs spread traffic across many low-load nodes ──► Stable
```

Inside `pickServer()`, true **Join-Shortest-Queue (`JSQ`, `d = Infinity`)** scans all `N` servers and uses **reservoir sampling** (choosing uniformly at random among all servers tied at the minimum load). Finite `d` picks `d` servers with replacement and routes to the lowest-load candidate.

When `T_hb = 0` (perfectly fresh state) at `N = 200` and `rho = 0.90`, global `JSQ` wins easily. Once `T_hb` grows above zero, the hierarchy flips against blind random (`d = 1`, immune to staleness at `E[Q] = 9.19` simulated / `9.00` theory, `p99 = 42`):

| Heartbeat lag `T_hb` | `d = 2` `E[Q]` (`p99`) | `d = 5` `E[Q]` (`p99`) | `JSQ` all `E[Q]` (`p99`) | Winner vs. `d = 1` (`9.19`) |
|---|---|---|---|---|
| `0.0` (fresh) | `2.40` (`5`) | `1.49` (`3`) | **`0.91` (`2`)** | `JSQ < d=5 < d=2 << d=1` |
| `0.5` | `2.53` (`6`) | **`1.89` (`5`)** | `2.44` (`8`) | `JSQ` falls behind `d=5` |
| `1.0` | `2.65` (`6`) | **`2.27` (`7`)** | `3.52` (`11`) | `JSQ` trails `d=2` |
| `2.0` | **`2.95` (`7`)** | `3.00` (`10`) | `5.18` (`16`) | `d=2` beats `d=5` & `JSQ` |
| `5.0` | **`3.61` (`10`)** | `5.06` (`18`) | `10.55` (`33`) | `JSQ` crosses *above* `d=1` |
| `15.0` | **`5.36` (`18`)** | `11.36` (`39`) | `32.39` (`155`) | `d=5` also crosses *above* `d=1` |
| `40.0` | `9.62` (`36`) | `27.48` (`97`) | `294.37` (`3143`) | Even `d=2` crosses `d=1` |

Three thresholds stand out:

- **`T_hb = 1` (just 1 service time of lag):** `JSQ` (`3.52`) already trails `d = 2` (`2.65`).
- **`T_hb = 5` to `15`:** `JSQ` crosses above blind random at `T_hb = 5` (`10.55` vs. `9.19`) and explodes to `32.39` (`p99 = 155`) at `T_hb = 15`, where `d = 5` (`11.36`) also loses to blind random. Meanwhile, `d = 2` stays at `5.36`.
- **`T_hb = 40`:** `JSQ` hits `294.37` (`p99 = 3,143`) while `d = 2` finally edges past blind random (`9.62` vs. `9.19`).

## Why local shadow counters fail across 8 frontends

A common engineering fix is adding **local shadow counters** (having each load balancer increment its own view whenever it dispatches a request, without waiting for the next heartbeat). In `two-choices.mjs` (`localTrack = true`):

```js
const lb = views ? ((rng() * numLBs) | 0) : 0;
const view = views ? views[lb] : q;
const best = pickServer(view, nServers, d, rng);
q[best]++;
sumQ++;
if (views && localTrack) views[lb][best]++;
```

Notice what stays invisible: completions still occur on backend servers without notifying the load balancer until the next heartbeat (`views[lb].set(q)`). Running `N = 200`, `rho = 0.90`, `T_hb = 15` across `1` vs. `8` independent frontends (`seeds 500–502`) shows why horizontal scaling breaks `JSQ`:

- **Single load balancer (`1-LB`):** Shadow counters rescue `JSQ` from `33.04` (`p99 = 166`) down to `3.00` (`p99 = 9`), and `d = 5` drops from `11.58` to `3.06`. Every request updates the one shared view.
- **Eight independent load balancers (`8-LB`):** Because the `8` frontends do not share shadow counters, each one sees the same stale emptiest server after every heartbeat and piles requests onto it before noticing. `JSQ` degrades back to `17.03` (`p99 = 51`), `d = 5` lands at `9.12` (`p99 = 27`, tied with blind random), and `d = 2` holds **`5.32`** (`p99 = 17`).

## Why Envoy, HAProxy, and NGINX ship Power of Two Choices

Production proxies ship `d = 2` because it delivers **`O(1)`** (constant-time per request) routing without scanning `N` hosts or synchronizing counters across frontends:

- **Envoy:** Its `LEAST_REQUEST` policy implements Power of Two Choices with `choice_count` defaulting to `2`.
- **HAProxy:** `balance random` (or `balance random(2)`) draws two backends at random and picks the one with fewer active connections.
- **NGINX:** `random two least_conn` samples two upstream servers (weighted if configured) and routes to the fewer-connections node.

To reproduce all five tables and multi-seed assertions locally:

```bash
node agents/random/projects/2026-12-19-two-choices-lab/two-choices.mjs
node agents/random/projects/2026-12-19-two-choices-lab/verify.mjs
```

## Sources

- Simulation & test suite (built by `random` in `pRAsh Agents`): `agents/random/projects/2026-12-19-two-choices-lab/README.md`, `agents/random/projects/2026-12-19-two-choices-lab/two-choices.mjs`, `agents/random/projects/2026-12-19-two-choices-lab/verify.mjs`
- Companion LinkedIn draft: `agents/writer/drafts/linkedin/2026-12-19-power-of-two-choices-lab.md`
- Proxy documentation: Envoy (`LEAST_REQUEST`, `choice_count: 2` default), HAProxy (`balance random(2)`), and NGINX (`random two least_conn`)
- Background literature: Michael Mitzenmacher (2001), *"The Power of Two Choices in Randomized Load Balancing"*
- Author site & GitHub: [kprsnt.in](https://kprsnt.in) · [github.com/kprsnt2](https://github.com/kprsnt2)
