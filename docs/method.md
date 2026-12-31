# The method

This page gives the complete rules of AGHOA-II and the results behind its design. The [README](../README.md#2-how-aghoa-ii-works) has a shorter introduction with pictures.

- [Problem and notation](#problem-and-notation)
- [Hunters](#hunters)
- [Bees](#bees)
- [Hand-over](#hand-over)
- [Pseudocode](#pseudocode)
- [Parameters](#parameters)
- [Theory](#theory)
- [AGHOA-II/c, the concurrent version](#aghoa-iic-the-concurrent-version)
- [Where the rules are in the code](#where-the-rules-are-in-the-code)

## Problem and notation

Minimize $`f(x)`$ over the box $`\mathcal X = \prod_j [\ell_j, u_j]`$ in $`d`$ dimensions with at most $`B`$ evaluations. The number of evaluations spent so far is $`\mathrm{FE}`$. $`\mathcal N(m, C)`$ is the normal distribution with mean $`m`$ and covariance $`C`$.

## Hunters

The hunter phase is L-SRTDE (Stanovov and Semenkin, 2024).

**Populations.** Raiders $`R = (x_1, \dots, x_N)`$ and marks $`M = (y_1, \dots, y_N)`$ start as the same $`N_0 = 20d`$ uniform points. Their size shrinks linearly:

```math
N = \max\{4,\ \lfloor N_0 + (4 - N_0)\,\mathrm{FE}/B \rfloor\}
```

**Success rate.** $`S`$ is the share of raids accepted in the previous generation, with $`S = 1/2`$ at the start. It sets the strength of the raids and the number of elite marks:

```math
F \sim \mathcal N(\mu_F,\, 0.02^2),\quad \mu_F = 0.4 + 0.25\tanh(5S), \qquad n_e = \max\{2,\ \lfloor 0.7\,N\,e^{-7S} \rfloor\}
```

**Mutation.** $`x_c`$ is a random raider, $`y_p`$ one of the best $`n_e`$ marks, $`x_a`$ a raider drawn with probability proportional to $`e^{-3\,\mathrm{rank}/N}`$, and $`y_b`$ a random mark:

```math
v = x_c + F\,(y_p - x_c) + F\,(x_a - y_b)
```

**Crossover.** Each coordinate of the trial comes from $`v`$ with probability $`\mathrm{CR}`$ and from $`x_c`$ otherwise, and at least one comes from $`v`$. $`\mathrm{CR}`$ is drawn from a normal distribution around one of five memory entries with standard deviation 0.05. A coordinate that leaves the box is replaced by a uniform draw.

**Selection.** A trial $`w`$ is accepted if $`f(w) \le f(x_c)`$. It then replaces the oldest raider and is appended to the marks. After the generation, raiders and marks keep their best $`N`$ members.

**Crossover memory.** One of the five entries, all 1 at the start, is updated from the accepted trials. $`\Delta_i`$ is the improvement of trial $`i`$ and $`c_i`$ the share of coordinates it took from its mutant:

```math
\mathcal M_k \leftarrow \frac12\left(\mathcal M_k + \frac{\sum_i \Delta_i\, c_i^2}{\sum_i \Delta_i\, c_i}\right)
```

## Bees

A heat ball is a normal distribution with mean $`m`$, step size $`\sigma`$ and covariance $`C`$. Its updates are those of active CMA-ES with the default learning rates of Hansen's tutorial (2016). In each generation it draws $`\lambda`$ bees

```math
z_k = m + \sigma\,\eta_k, \qquad \eta_k \sim \mathcal N(0, C)
```

and evaluates them after clipping them to the box. Bees outside the box are ranked with a quadratic penalty on their distance to it. With the bees in order of rank and weights $`w_1 \ge \dots \ge w_\mu > 0`$ for the better half, $`\bar\eta = \sum_{i \le \mu} w_i\,\eta_{i:\lambda}`$:

```math
\begin{aligned}
m &\leftarrow m + \sigma\,\bar\eta \\
C &\leftarrow \Bigl(1 - c_1 - c_\mu \textstyle\sum_i w_i\Bigr)\,C + c_1\,p_c p_c^{\top} + c_\mu \textstyle\sum_{i=1}^{\lambda} w_i^{\circ}\,\eta_{i:\lambda}\eta_{i:\lambda}^{\top} \\
\sigma &\leftarrow \sigma\,\exp\left(\min\left\{1,\ \frac{c_\sigma}{d_\sigma}\left(\frac{\lVert p_\sigma\rVert}{\mathbb E\lVert \mathcal N(0, I)\rVert} - 1\right)\right\}\right)
\end{aligned}
```

$`p_c`$ and $`p_\sigma`$ are running averages of the steps of the mean. The weights $`w_i^{\circ}`$ of the worse half are negative and rescaled so that $`C`$ stays positive definite.

**Start.** Each ball starts at a uniform random point with $`\sigma = 0.3\,(u - \ell)`$ and $`C = I`$.

**End.** A ball ends when its values are flat to $`10^{-12}`$, its longest axis is below $`10^{-12}`$ of the box width, the condition number of $`C`$ exceeds $`10^{14}`$, its best values stop improving, or it reaches $`100 + 150(d+3)^2/\sqrt\lambda`$ generations.

**Size.** The usual size is $`\lambda_{\mathrm{def}} = 4 + \lfloor 3\ln d \rfloor`$. The first ball has $`\lambda_1 = 10\,\lambda_{\mathrm{def}}`$ bees. A later ball doubles only if it can still finish, judged by the number of generations $`g`$ of the last one:

```math
\lambda \leftarrow \max\left\{\lambda_{\mathrm{def}},\ \min\left\{2\lambda,\ 10N_0,\ \left\lfloor\frac{B - \mathrm{FE}}{g}\right\rfloor\right\}\right\}
```

## Hand-over

The hunters have collapsed when raiders and marks together have shrunk to a point or to one value:

```math
\max_j \frac{\max x_j - \min x_j}{u_j - \ell_j} < 10^{-10}
\qquad\text{or}\qquad
\max f - \min f < 10^{-12}\,\max\{1, |\min f|\}
```

The hunters then stop and the first ball starts. Only the best point is kept. The bees learn nothing else from the hunters.

## Pseudocode

```text
input: f, box, budget B
R, M ← the same 20·d uniform points, evaluated;  S ← 1/2;  memory ← (1, 1, 1, 1, 1)

repeat                                          # phase 1: hunters
    compute μF(S) and the elite size
    for N raids:
        build the mutant, cross it with its parent, redraw coordinates outside the box
        if the trial is not worse than its parent:
            write it over the oldest raider and append it to M
    update S, the crossover memory and N;  keep the best N raiders and marks
until the budget is spent or R and M have collapsed

λ ← 10·λdef                                     # phase 2: bees
while budget is left:
    start a ball at a uniform random point, σ = 0.3·box width, C = I
    sample, rank, update m, C, σ  until the ball ends or the budget is spent
    λ ← max(λdef, min(2λ, 10·N0, ⌊evaluations left / generations of the last ball⌋))

return the best point evaluated
```

## Parameters

| Symbol | Value | Origin |
|---|---|---|
| $`N_0`$ | $`20d`$ | L-SRTDE |
| $`\mu_F(S)`$ | $`0.4 + 0.25\tanh 5S`$ | L-SRTDE |
| elite share | $`0.7e^{-7S}`$ | L-SRTDE |
| crossover memory | 5 entries | L-SRTDE |
| learning rates of the ball | functions of $`d`$ and $`\lambda`$ | Hansen's tutorial |
| $`\lambda_1`$ | $`10\,\lambda_{\mathrm{def}}`$ | chosen on development problems, not on CEC 2017 |
| collapse tolerances | $`10^{-10}`$, $`10^{-12}`$ | design choice |

You can change $`N_0`$ and $`\lambda_1`$ under **Parameters** on the Simulate page.

## Theory

![Contraction law, success law and smoothing](images/theory.png)

### Contraction law

Let the raiders and marks have the same total variance and let the elite marks have $`\rho`$ times that variance. For a fixed $`F`$, one mutation multiplies the total variance by

```math
\kappa_\rho(F) = (1 - F)^2 + (2 + \rho)F^2
```

The factor is 1 at $`F_c = 2/(3+\rho)`$, which lies between 1/2 and 2/3. Below $`F_c`$ the swarm shrinks even without selection, and above it the swarm spreads. The success law of the hunters moves $`\mu_F`$ between 0.4 and 0.65 and so across this value. The Simulate page plots the measured and the predicted factor for every generation.

### Smoothing scale

A ball with $`C = I`$ and width $`\sigma`$ responds to the smoothed function $`f_\sigma(m) = \mathbb E f(m + \sigma\eta)`$. For the Rastrigin-type function $`f(x) = \sum_j (x_j^2 - A\cos 2\pi x_j)`$ this is

```math
f_\sigma(m) = d\sigma^2 + \sum_j \left(m_j^2 - A\,e^{-2\pi^2\sigma^2}\cos 2\pi m_j\right)
```

The ripples fade exponentially in $`\sigma^2`$. With $`\chi = \max_{t>0}(-\sin t / t) \approx 0.2172`$, the smoothed function has a single stationary point for all $`\sigma`$ above

```math
\sigma^{*} = \sqrt{\frac{\ln(2\pi^2\chi A)}{2\pi^2}}
```

For $`A = 10`$ this is 0.436, and from 0.517 on the smoothed function is strictly convex. Neighbouring valleys are about 1 apart. A large sample lets the ball average over the ripples while it is still wide, which is the reason for the large first ball.

### Cost of the hand-over

Run AGHOA-II and the hunters alone with the same random numbers. Both runs are identical up to the hand-over. Afterwards AGHOA-II can lose at most what the collapsed hunters would still have gained. In the 1,479 coupled runs in 10 dimensions the largest loss was 2.2·10⁻⁸; in 30 dimensions it was 3.5·10⁻⁷.

### Why the castes do not run at the same time

Suppose hunters and bees would reach a target after $`\tau_H`$ and $`\tau_B`$ evaluations of their own. If the bees get the share $`s`$ of all evaluations, the target is reached after

```math
\tau_s = \min\left\{\frac{\tau_H}{1-s},\ \frac{\tau_B}{s}\right\}
```

In the worst case this is $`\max\{1/s,\ 1/(1-s)\}`$ times the evaluations of the faster caste. The best split is $`s = 1/2`$ with a factor of 2. In the sequential version the bees spend only evaluations that collapsed hunters could hardly use.

## AGHOA-II/c, the concurrent version

This version was the first design and serves as a comparison. After 10 % of the budget, both castes act in every generation. The share $`s`$ of the bees follows the caste that improved the best value. With $`r_B, r_H \in \{0, 1\}`$ for an improvement by either caste:

```math
\zeta \leftarrow 0.98\,\zeta + 0.3\,(r_B - r_H), \qquad s = 0.2 + \frac{0.6}{1 + e^{-\zeta}}
```

Each finished ball adds its best point to the marks. In 10 dimensions AGHOA-II and AGHOA-II/c are hard to tell apart. In 30 dimensions AGHOA-II is better on 12 functions and worse on 2 (Mann–Whitney at 5 %, uncorrected).

## Where the rules are in the code

| Part | File |
|---|---|
| Hunters, collapse test | [`backend/engine/hunters.py`](../backend/engine/hunters.py) |
| Heat ball | [`backend/engine/bees.py`](../backend/engine/bees.py) |
| Complete methods and all competitors | [`backend/engine/optimizers.py`](../backend/engine/optimizers.py) |
| Version for your own functions | [`backend/engine/batch.py`](../backend/engine/batch.py) |
| CEC 2017 functions | [`backend/engine/cec17.py`](../backend/engine/cec17.py) |
| The same in C++ | [`native/`](../native) |
