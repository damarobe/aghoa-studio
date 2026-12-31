# Replicating the study

## Protocol

| | |
|---|---|
| Functions | CEC 2017, f1 and f3 to f30 (29 functions) |
| Dimensions | 10, 30, 50 |
| Budget | 10,000·d evaluations per run |
| Runs | 51 per function in 10 and 30 dimensions, 25 in 50 dimensions |
| Methods | AGHOA-II, AGHOA-II/c, L-SRTDE, jSO, L-SHADE, IPOP-CMA-ES in all dimensions; DE, ABC, PSO, GWO, AGHOA-I in 10 and 30 dimensions |
| Error | difference to the known minimum; values below 10⁻⁸ count as 0 |
| Tests | two-sided Mann–Whitney per function at 5 %, uncorrected and with Holm's correction over the 29 functions |
| Ranks | by mean error, averaged over the functions |

The stored results are in `data/study.npz`: every final error, quartiles of the error curves, hand-over times and the coupled runs. Each run has a fixed seed that depends on the method, function, dimension and run number.

## Two engines

| | C++ engine | Python engine |
|---|---|---|
| What it is | the program that produced the stored runs | the same steps in Python, compiled by Numba |
| Needs | `g++` or `clang++` | nothing extra |
| Expected result | the stored errors, up to rounding differences between compilers and processors | the same statistics; some runs differ |

Individual runs of the Python engine can differ because the last digits of a sum depend on the order of operations. A difference of 10⁻¹⁶ can change which of two almost equal points is better, and from there the run takes another path.

## What was checked

The checks ran on one Linux computer.

**C++ engine.** AGHOA-II and L-SRTDE on f1, f5, f10 and f20 in 10 dimensions, 51 runs each: all 408 runs gave the stored error.

**Python engine, 10 dimensions, all 51 runs on all 29 functions.** The last column counts the functions on which the new and the stored runs differ at 5 %. About 1.5 of 29 would be expected by chance.

| Method | Runs with the stored error | Functions that differ |
|---|---|---|
| AGHOA-II | 79.0 % | 0 |
| AGHOA-II/c | 54.6 % | 0 |
| L-SRTDE | 92.3 % | 0 |
| jSO | 66.7 % | 0 |
| L-SHADE | 48.1 % | 0 |
| IPOP-CMA-ES | 41.9 % | 1 |
| DE | 76.9 % | 0 |
| ABC | 85.5 % | 0 |
| PSO | 97.2 % | 0 |
| GWO | 100 % | 0 |
| AGHOA-I | 100 % | 0 |

**Python engine, 30 dimensions, 10 runs per function.**

| Method | Runs with the stored error | Functions that differ |
|---|---|---|
| AGHOA-II | 75.9 % | 0 |
| AGHOA-II/c | 25.5 % | 0 |
| L-SRTDE | 77.9 % | 0 |
| IPOP-CMA-ES | 22.8 % | 1 |

The Python engine was not checked in 50 dimensions.

## Repeat the checks

In the app, open **Study → Replicate**. From the command line:

```sh
python tests/verify_port.py --d 10                               # all methods, all runs
python tests/verify_port.py --d 30 --runs 10 --algs aghoa2,ipop  # a selection
```

The whole study takes several hours of processor time. The page shows an estimate before you start.

## Build the C++ engine by hand

```sh
mkdir -p native/build
unzip data/cec2017_input.zip -d native/build/input_data
g++ -O3 -march=native -std=c++17 -w native/main.cpp -o native/build/aghoa
cd native/build
./aghoa 17 10 100000 51 5,10 aghoa2s out.bin
```

The arguments are suite (17 for CEC 2017), dimension, budget, runs, functions, method and output file. The output holds 204 numbers of type `float64` per run: function, run, final error, seconds and 200 points of the error curve.

In the C++ program AGHOA-II is called `aghoa2s` and AGHOA-II/c is called `aghoa2`. `aghoa2s:pair=1` uses the seeds of the L-SRTDE runs, which gives the coupled runs.

## Redraw the figures

```sh
pip install matplotlib
python scripts/make_figures.py
```
