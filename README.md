# AGHOA Studio

[![CI](https://github.com/damarobe/aghoa-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/damarobe/aghoa-studio/actions/workflows/ci.yml)
[![License: GPL v3](https://img.shields.io/badge/license-GPL--3.0-blue.svg)](LICENSE)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)

AGHOA Studio is a browser app for **AGHOA-II**, a global optimizer modelled on the Asian giant hornet. You can watch the method work on a 3D landscape, race it against ten other optimizers, browse the results of the CEC 2017 study, and run that study again on your own computer.

AGHOA-II minimizes a function of up to a few dozen continuous variables inside a box. It needs only function values, no gradients.

![One run of AGHOA-II on a 3D map of the Rastrigin function. The hunters gather in one valley and stop. A cloud of bees then spreads over the map and finds a deeper valley.](docs/images/run.gif)

*One run on the Rastrigin function with 8,000 evaluations. Red raiders and blue marks are the hunters; yellow hexagons are the bees. The curve under the map shows the best error so far.*

## Contents

1. [Install and start](#1-install-and-start)
2. [How AGHOA-II works](#2-how-aghoa-ii-works)
3. [Tutorial](#3-tutorial)
4. [Results of the study](#4-results-of-the-study)
5. [Use the optimizer in your own code](#5-use-the-optimizer-in-your-own-code)
6. [Repository layout and tests](#6-repository-layout-and-tests)
7. [Citation, licence and references](#7-citation-licence-and-references)

More detail: [the method with all equations](docs/method.md) · [installation problems](docs/installation.md) · [replicating the study](docs/replication.md) · [REST API](docs/api.md) · [changelog](CHANGELOG.md)

## 1. Install and start

You need **Python 3.10 or newer** and a browser with WebGL 2, which current versions of Chrome, Edge, Firefox and Safari have.

```sh
git clone https://github.com/damarobe/aghoa-studio.git
cd aghoa-studio
```

| System | Start the app |
|---|---|
| Windows | double-click `start.bat` |
| macOS, Linux | `./start.sh` |
| An environment of your own | `pip install -r requirements.txt`, then `python run.py` |

The start scripts create a virtual environment in `.venv`, install the packages and open <http://localhost:8017>. Stop the app with Ctrl+C.

- **First start.** The app compiles its engine, which takes one to two minutes. The header shows the progress. Later starts reuse the compiled code.
- **PyTorch** is the largest download, and only the Neural lab uses it. To leave it out, run `pip install -r requirements-core.txt` and then `python run.py`.
- **Another port:** `python run.py --port 9000`. Add `--no-browser` to keep the browser closed.
- **Offline use** works once the packages are installed. The page loads nothing from other servers.

If something fails, see [docs/installation.md](docs/installation.md).

## 2. How AGHOA-II works

The method has two castes that act one after the other. **Hunters** converge fast. **Bees** search widely and take over when the hunters are stuck.

```mermaid
flowchart TD
    A["Draw 20·d random points"] --> B["Hunters: raids steered by<br/>their success rate"]
    B --> C(["Raiders and marks collapsed?"])
    C -- no --> B
    C -- yes --> D["Bees form a wide heat ball<br/>at a random place"]
    D --> E["The ball learns the<br/>landscape and shrinks"]
    E --> F(["Budget left?"])
    F -- "yes: new ball,<br/>up to twice as many bees" --> D
    F -- no --> G["Return the best point"]
```

The six maps below show one run in two dimensions. The random seed was picked because the hunters fail in it.

![Six maps of one run: random start, hunters gathering, collapse in a false valley at error 0.99, a wide ball of bees, a later ball around the true optimum, and the final state at error 3.5e-12.](docs/images/phases.png)

### Hunters

The hunters keep two populations of equal size: **raiders**, the places they are now, and **marks**, the best places found so far. A raid starts at a raider $`x_c`$, moves toward one of the best marks $`y_p`$, and adds the difference between a good raider $`x_a`$ and a random mark $`y_b`$:

```math
v = x_c + F\,(y_p - x_c) + F\,(x_a - y_b)
```

The strength $`F`$ is not fixed. Hunters measure the share $`S`$ of raids that succeeded in the last generation. Many successes give strong raids that copy only the very best marks. Few successes give weaker raids that copy from more marks:

```math
\mu_F = 0.4 + 0.25\tanh(5S), \qquad \text{elite share} = 0.7\,e^{-7S}
```

This phase is the L-SRTDE algorithm of Stanovov and Semenkin [1], which won the CEC 2024 competition. The left chart below shows why the strength matters. Up to a critical value $`F_c`$, between 0.5 and 0.67, each mutation shrinks the swarm. Above it, the swarm spreads.

### Bees

The bees form a **heat ball**, a cloud of points drawn from a normal distribution. After each generation the ball moves toward its best bees, stretches along directions that paid off, and adjusts its width. These updates are those of CMA-ES [2].

A bee cloud reacts to the average of the landscape around it, so a wide ball does not notice small ripples. In the right chart below, the grey curve is a Rastrigin function with ripples of height 10. A ball of width 0.517 or more sees only one valley. For this reason the first ball is large: it has ten times the usual number of bees.

![Three charts. Left: the spread after one mutation falls below 1 up to a raid strength of 0.625 and rises above it; sampled dots lie on the formula. Middle: mean strength rises and elite share falls with the success rate. Right: a Rastrigin function and its smoothed versions for ball widths 0.3 and 0.517.](docs/images/theory.png)

### The hand-over

After every generation the hunters check whether raiders and marks have collapsed: all of them lie within $`10^{-10}`$ of the box width, or their values agree to $`10^{-12}`$. From then on more raids would find almost nothing. The bees receive every evaluation that is left.

The first ball starts at a random place and not at the hunters' best point. A ball at that point would only confirm it, while a ball elsewhere can find a better valley. The best point is kept in any case. If the hunters never collapse, the bees never start and the run is an ordinary L-SRTDE run.

The other option is to run both castes at the same time. The app includes that version as AGHOA-II/c. Splitting the budget has a price: in the worst case an even split needs twice the evaluations of the faster caste, and no fixed split does better.

[docs/method.md](docs/method.md) gives all update rules, the pseudocode, the parameters and the theory.

## 3. Tutorial

The steps build on each other and take about 20 minutes. Start the app and wait until the header says **Engine ready**.

### Step 1. Watch a run

The **Simulate** page opens with the run from the animation above.

![The Simulate page: settings on the left, the 3D map in the middle, the convergence curve below it and measurements on the right.](docs/images/simulate.png)

1. Let the run play. The height of the map is the error, so low ground is good. The cross marks the true optimum.
2. Drag the map to turn it, scroll to zoom, Shift-drag to move it. A double-click resets the view, and **Map** shows it from above.
3. Drag along the curve under the map. This curve is the timeline: red marks the hunter phase, yellow the bee phase, and the dashed line is the hand-over.
4. Stop at the dashed line. The curve is flat at an error of about 1, because the hunters sit in the wrong valley. Move right and watch the second ball find the right one.

Space plays and pauses, and the arrow keys move one frame at a time.

### Step 2. Read the measurements

The charts on the right follow the same timeline.

| Chart | What to look for |
|---|---|
| Raid strength F | The dashed line is the neutral strength. Above it, mutation spreads the swarm. |
| Spread after one mutation | Red is measured, blue is the prediction of the theory. They should lie close together. |
| Successful raids | The success rate that steers the raid strength |
| Width of the heat ball | Falls until the ball ends; each jump upward is a new ball |
| Bees per generation | Grows with each new ball while the budget allows it |

Now change **Method** to *Hunters only*. The error stays near 1 to the end. Then try *New seed* a few times: on many seeds the hunters find the right valley without help.

### Step 3. Go beyond two dimensions

1. Set **Test problems** to *CEC 2017*, **Function** to *f10 Schwefel* and **Dimension** to *10*.
2. Under **Repeat a run of the study**, choose *Run 6*.

![A 10-dimensional run in the dark theme. The landscape is a slice, and the part outside the search box is faded.](docs/images/simulate-dark.png)

A 10-dimensional landscape cannot be drawn, so the map shows a flat slice through the best point. The axes are the two directions along which the search moved most. Raiders and bees stand at their own values and can float above the slice. In this run the hunters stop at an error of 15.1 and the bees bring it down to 0.25.

### Step 4. Try your own function

Set **Test problems** to *Your own formula* and enter, for example:

```
sum((x**2 - 1)**2) + 0.3*sin(9*x[0])*cos(7*x[1])
```

with the range −2 to 2.

![A formula with four main valleys and small ripples, with raiders and marks in several of them.](docs/images/formula.png)

`x` is the point, `x[0]` its first coordinate, `i` the vector 1, 2, …, d and `d` the dimension. The available functions are `sin`, `cos`, `tan`, `exp`, `log`, `sqrt`, `abs`, `tanh`, `arctan`, `floor`, `sign`, `sum`, `prod`, `mean`, `max` and `min`. The formula must return one number per point, so wrap terms over all coordinates in `sum(...)`.

### Step 5. Race the optimizers

Open **Race**. It starts with 15 runs of six methods on f10 in 10 dimensions.

![The Race page: median error curves on the left, the final error of every run on the right, and a table with tests below.](docs/images/race.png)

- The left chart shows the median error of each method. The band holds the middle half of the AGHOA-II runs.
- The right chart shows every single run. Look at the spread as well as the median.
- The table tests AGHOA-II against each other method. *Not distinguishable* means that the runs do not show a difference. It does not prove that the methods are equal.

Choose other methods, functions and dimensions, and raise **Runs** to detect smaller differences. **Download runs (CSV)** saves the final errors.

### Step 6. Explore the study

**Study** shows all stored runs behind the paper.

![The Study page: average ranks, wins and losses, and a map of the test results per function.](docs/images/study.png)

| Tab | Content |
|---|---|
| Overview | average ranks, test results per function, targets reached over time; select a cell to open that function |
| Function by function | error curves and every final error on one function |
| Hand-over | when the hunters collapsed, and what the bees added when both methods used the same random numbers |
| Tables | mean errors, the effect of each part of the method, the classical functions |

Switch between **Uncorrected** and **Holm-corrected**. With 29 functions, some differences appear by chance, and the correction removes most of those.

![The Hand-over tab: hand-over times per function, and final errors with and without bees for the same random numbers.](docs/images/handover.png)

### Step 7. Run the study again

Open **Study**, then **Replicate**. Choose methods, functions and the number of runs, and press **Start replication**. The app uses the seeds of the stored runs and compares the results.

![The Replicate tab after 60 runs with the C++ engine: all runs gave the stored error.](docs/images/replicate.png)

There are two engines. The C++ engine is the program of the study; it should return the stored errors. The Python engine follows the same steps, but some runs take a different path because of rounding. Its statistics should agree. [docs/replication.md](docs/replication.md) explains the difference and lists what was checked.

### Step 8. Play with the theory

**Theory** lets you move the parameters of four results. Move *Raid strength F* past the dashed line, or raise *Ball width σ* until the ripples vanish.

![The Theory page with the contraction law and the success law.](docs/images/theory-page.png)

### Step 9. Train a neural network

**Neural lab** trains a small PyTorch network twice: with AGHOA-II, which only compares losses, and with Adam, which uses gradients.

![The Neural lab: decision maps of both networks on a two-spiral data set, and their losses.](docs/images/neural.png)

The page starts with *step* units. A step has zero slope almost everywhere, so backpropagation passes no signal from the data to the first layer. Change **Hidden units** to *Tanh*, where gradients work, and compare again. This page is a demonstration. The study does not cover neural networks.

## 4. Results of the study

The study used the 29 functions of the CEC 2017 benchmark [6] with 10,000·d evaluations per run. There were 51 runs per function in 10 and 30 dimensions and 25 runs in 50 dimensions.

![Average ranks in 10, 30 and 50 dimensions with 95 % intervals. AGHOA-II is first in 10 and 50 dimensions and second to L-SRTDE in 30.](docs/images/ranks.png)

*Average rank by mean error; lower is better. The bars are 95 % bootstrap intervals over the 29 functions. The five classical methods were not run in 50 dimensions.*

![Number of functions on which AGHOA-II is better, not distinguishable or worse than four strong methods, per dimension.](docs/images/tests.png)

*Two-sided Mann–Whitney tests per function at 5 % after Holm's correction.*

**What the results show**

- AGHOA-II is ahead of jSO, L-SHADE and IPOP-CMA-ES over the suite in 30 and 50 dimensions.
- It improves on L-SRTDE in 10 dimensions: better on 6 functions, worse on 1 and not distinguishable on 22. After Holm's correction 3 of the 6 remain.
- With the same random numbers in 10 dimensions, the bees improved 195 of 1,479 runs. In no run did the hunters alone end lower by more than 2.2·10⁻⁸.

**What they do not show**

- AGHOA-II is not better than L-SRTDE in 30 and 50 dimensions. There the hunters collapse late and leave the bees little to spend.
- IPOP-CMA-ES is better on most simple multimodal functions in 30 and 50 dimensions, such as f5.
- Several recent optimizers were not compared, and all results are for artificial functions with this one budget.

![Median error over the budget on four functions in 10 dimensions.](docs/images/convergence.png)

*Median error of 51 runs in 10 dimensions on four chosen functions. The band holds the middle half of the AGHOA-II runs, and the dotted line is the median hand-over. After the hand-over the bees improve f5 and f10. jSO ends lower on f17.*

## 5. Use the optimizer in your own code

Run this from the repository folder:

```python
import numpy as np
from backend.engine.batch import BatchRun

def f(X):                       # X has the shape (n, d); return n values
    return np.sum((X - 1) ** 2, axis=1)

run = BatchRun(f, lo=[-5] * 10, hi=[5] * 10, budget=50_000, seed=1)
x, value = run.run()
print(value, run.tau)           # run.tau: evaluations used at the hand-over, or None
```

`BatchRun` passes a whole generation to `f` at once, which suits NumPy, PyTorch and parallel simulations. Its raids therefore see the raiders as they were at the start of the generation, while the engine of the study updates them one by one. Use the Replicate page or `tests/verify_port.py` for results that must match the study.

Practical advice:

- Plan at least 1,000 evaluations per dimension. With much less the hunters do not finish and the method is not a good choice.
- The method handles box limits only. Other constraints need a penalty in `f`.
- Scale the variables so that their ranges are similar.

## 6. Repository layout and tests

```
run.py                   starts the server and the browser
start.bat, start.sh      install the packages on the first start, then call run.py
backend/app.py           REST API (FastAPI)
backend/engine/          optimizers, test functions and the recorder behind the animation
backend/experiments.py   races and replications          backend/stats.py    tests and ranks
backend/neural.py        PyTorch training                backend/native.py   optional C++ engine
frontend/                HTML, CSS, JavaScript, WebGL 2 view, Plotly.js
data/                    stored runs of the study and the CEC 2017 input data
native/                  C++ sources of the study
docs/                    method, installation, replication and API
scripts/make_figures.py  draws the figures of this page
tests/                   self-checks
```

```sh
python tests/check.py                 # engine, test functions and formula parser
python tests/smoke.py                 # starts the server and calls the API
python tests/ui.py                    # opens every page in Chromium; needs Playwright
python tests/verify_port.py --d 10    # compares the Python engine with all stored runs; about half an hour
```

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## 7. Citation, licence and references

If you use the app or the method, please cite it. GitHub shows the entry under **Cite this repository**, taken from [CITATION.cff](CITATION.cff).

The code is released under [GPL-3.0](LICENSE), because the hunter phase derives from the L-SRTDE code, which has that licence. [NOTICE.md](NOTICE.md) lists all third-party parts.

1. V. Stanovov, E. Semenkin. Success Rate-based Adaptive Differential Evolution L-SRTDE for CEC 2024 Competition. *IEEE CEC*, 2024. [doi:10.1109/CEC60901.2024.10611907](https://doi.org/10.1109/CEC60901.2024.10611907)
2. N. Hansen. The CMA Evolution Strategy: A Tutorial. 2016. [arXiv:1604.00772](https://arxiv.org/abs/1604.00772)
3. A. Auger, N. Hansen. A Restart CMA Evolution Strategy With Increasing Population Size. *IEEE CEC*, 2005. [doi:10.1109/CEC.2005.1554902](https://doi.org/10.1109/CEC.2005.1554902)
4. R. Tanabe, A. S. Fukunaga. Improving the search performance of SHADE using linear population size reduction. *IEEE CEC*, 2014. [doi:10.1109/CEC.2014.6900380](https://doi.org/10.1109/CEC.2014.6900380)
5. J. Brest, M. S. Maučec, B. Bošković. Single objective real-parameter optimization: Algorithm jSO. *IEEE CEC*, 2017. [doi:10.1109/CEC.2017.7969456](https://doi.org/10.1109/CEC.2017.7969456)
6. N. H. Awad, M. Z. Ali, J. J. Liang, B. Y. Qu, P. N. Suganthan. Problem definitions and evaluation criteria for the CEC 2017 special session and competition on single objective real-parameter numerical optimization. Technical report, Nanyang Technological University, 2016.
