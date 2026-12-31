"""Draws the figures of the documentation from the engine and the stored study runs.

    pip install matplotlib
    python scripts/make_figures.py            # writes PNG files to docs/images
"""
import base64
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Ellipse  # noqa: E402
from PIL import Image  # noqa: E402
from scipy.stats import rankdata  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend import stats  # noqa: E402
from backend.engine.simulate import simulate  # noqa: E402

INK, MUTED, LINE = "#14211F", "#52625E", "#C9D2CD"
RAIDER, MARK, BEE, BEE_FILL = "#D1431A", "#0878B0", "#8F6700", "#F2B21B"
COLOR = dict(aghoa2="#D1431A", lsrtde="#0878B0", jso="#B98500", lshade="#6A4BC0", ipop="#2C9A6C", aghoa2c="#8E2A5C")
NAME = dict(aghoa2="AGHOA-II", aghoa2c="AGHOA-II/c", lsrtde="L-SRTDE", jso="jSO", lshade="L-SHADE", ipop="IPOP-CMA-ES",
            de="DE", abc="ABC", pso="PSO", gwo="GWO", aghoa1="AGHOA-I")
SHAPE = dict(aghoa2="o", lsrtde="s", jso="D", lshade="^", ipop="P", aghoa2c="o")
WIDTH = 7.2


def style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 9, "axes.labelsize": 9, "xtick.labelsize": 8,
        "ytick.labelsize": 8, "legend.fontsize": 8, "axes.spines.top": False, "axes.spines.right": False,
        "axes.edgecolor": MUTED, "axes.labelcolor": INK, "text.color": INK, "xtick.color": INK, "ytick.color": INK,
        "axes.titlelocation": "left", "legend.frameon": False, "savefig.dpi": 220, "figure.facecolor": "white"})


def load():
    z = np.load(ROOT / "data/study.npz")
    return {k: z[k] for k in z.files}, json.loads((ROOT / "data/study.json").read_text())


def phases():
    """Six moments of one 2-D run."""
    r = simulate(1, 3, 2, 8000, "aghoa2", 38, {})
    pts = np.frombuffer(base64.b64decode(r["points"]), np.float32).reshape(-1, 3)
    s = r["surface"]
    Z = np.frombuffer(base64.b64decode(s["z"]), np.float32).reshape(s["n"], s["n"])
    fe, best, F = np.array(r["rows"]["fe"]), np.array(r["rows"]["best"]), r["frames"]
    at = np.array([fe[f["i"]] for f in F])
    bees = [k for k, f in enumerate(F) if "g" in f]
    drop = next(k for k in bees if best[F[k]["i"]] < 0.5)
    pick = [(0, "Hunters start at random"), (int(np.argmin(abs(at - 330))), "Raids pull them together"),
            (bees[0] - 1, "Collapse in a false valley"), (bees[0], "The bees start a wide ball"),
            (drop, "A ball reaches the right valley"), (int(np.argmin(abs(at - 6700))), "The ball closes in")]
    cmap = LinearSegmentedColormap.from_list("m", ["#8FB0A8", "#C6D5CE", "#F4F7F4"])
    fig, axes = plt.subplots(2, 3, figsize=(WIDTH, 5.5), sharex=True, sharey=True, layout="constrained")
    g = np.linspace(*s["x"], s["n"])
    for k, (ax, (i, title)) in enumerate(zip(axes.flat, pick)):
        f = F[i]
        ax.contourf(g, g, Z, 14, cmap=cmap)
        ax.contour(g, g, Z, 14, colors="#1E3A36", linewidths=.35, alpha=.4)
        for key, style_ in (("m", dict(marker="o", s=26, facecolors="none", edgecolors=MARK, linewidths=1.3)),
                            ("r", dict(marker="o", s=13, c=RAIDER, edgecolors=INK, linewidths=.4)),
                            ("b", dict(marker="h", s=20, c=BEE_FILL, edgecolors=INK, linewidths=.5))):
            if key in f:
                a, n = f[key]
                ax.scatter(pts[a:a + n, 0], pts[a:a + n, 1], zorder=4, clip_on=False, **style_)
        if "g" in f:
            mx, my, a, b, c = f["g"]
            w, V = np.linalg.eigh([[a, b], [b, c]])
            ang = np.degrees(np.arctan2(V[1, 1], V[0, 1]))
            for q in (1, 2):
                for col, lw in ((INK, 2.6), (BEE_FILL, 1.5)):
                    ax.add_patch(Ellipse((mx, my), 2 * q * w[1] ** .5, 2 * q * max(w[0], 0) ** .5, angle=ang, fill=False,
                                         ec=col, lw=lw, zorder=3))
        ax.plot(*r["optimum"], "x", color=INK, ms=9, mew=2, zorder=5)
        ax.set_title(f"{k + 1}  {title}\n{at[i]:,.0f} evaluations, error {best[f['i']]:.2g}", linespacing=1.35)
        ax.set(xlim=s["x"], ylim=s["y"], aspect="equal", xticks=[-5, 0, 5], yticks=[-5, 0, 5])
    for ax in axes[1]:
        ax.set_xlabel("$x_1$")
    for ax in axes[:, 0]:
        ax.set_ylabel("$x_2$")
    h = [Line2D([], [], ls="", marker="o", mfc=RAIDER, mec=INK, mew=.4, ms=5), Line2D([], [], ls="", marker="o", mfc="none", mec=MARK, mew=1.3, ms=6),
         Line2D([], [], ls="", marker="h", mfc=BEE_FILL, mec=INK, mew=.5, ms=6), Line2D([], [], color=BEE_FILL, lw=2), Line2D([], [], ls="", marker="x", color=INK, ms=7, mew=2)]
    fig.legend(h, ["raiders", "marks", "bees", "heat ball, 1σ and 2σ", "true optimum"], loc="outside lower center", ncols=5)
    return fig


def theory():
    """The two laws of the hunters and the smoothing of the heat ball."""
    fig, (a, b, c) = plt.subplots(1, 3, figsize=(WIDTH, 2.75), layout="constrained")
    rho, F = 0.2, np.linspace(0, 1, 200)
    a.plot(F, (1 - F) ** 2 + (2 + rho) * F ** 2, color=MARK, lw=2, label="formula")
    r = np.random.default_rng(7)
    x, y, e = np.linspace(0, 1, 11), [], []
    for q in x:
        v = []
        for _ in range(12):
            X, T, E = r.normal(size=(200, 10)), r.normal(size=(200, 10)), rho ** .5 * r.normal(size=(200, 10))
            i = r.integers(200, size=(4, 800))
            v.append((X[i[0]] + q * (E[i[1]] - X[i[0]]) + q * (X[i[2]] - T[i[3]])).var(0).sum() / X.var(0).sum())
        y.append(np.mean(v))
        e.append(np.std(v, ddof=1))
    a.errorbar(x, y, e, fmt="o", ms=4, color=RAIDER, lw=1, label="sampled, mean ± SD", zorder=3)
    fc = 2 / (3 + rho)
    a.axhline(1, color=MUTED, lw=.8)
    a.plot([fc, fc], [0, 1], color=INK, lw=1, ls="--")
    a.text(fc + .02, .1, f"$F_c$ = {fc:.3f}")
    a.set(xlabel="raid strength $F$", ylabel="spread after one mutation κ", xlim=(-.03, 1.05), ylim=(0, 2.9), title="Contraction law, ρ = 0.2")
    a.legend(loc="upper left")
    S = np.linspace(0, 1, 200)
    b.plot(S, .4 + .25 * np.tanh(5 * S), color=RAIDER, lw=2)
    b.plot(S, .7 * np.exp(-7 * S), color=MARK, lw=2, ls="--")
    b.text(.98, .68, "mean strength $\\mu_F$", ha="right")
    b.text(.3, .14, "elite share")
    b.set(xlabel="share of successful raids $S$", ylabel="value", ylim=(0, .8), xlim=(-.03, 1.05), title="Success law")
    m = np.linspace(-2.2, 2.2, 600)
    for s, col, lw, ls in ((0, "#8A9793", 1.2, "-"), (.3, BEE, 1.8, "--"), (.517, INK, 2.2, "-")):
        c.plot(m, s * s + m * m - 10 * np.exp(-2 * np.pi ** 2 * s * s) * np.cos(2 * np.pi * m), color=col, lw=lw, ls=ls, label=f"σ = {s:g}")
    c.set(xlabel="centre of the ball $m$", ylabel="smoothed value", ylim=(-11, 36), title="What a heat ball sees")
    c.legend(loc="upper center", borderaxespad=0)
    return fig


def rank_table(A, M, d):
    """Average rank by mean error, with a 95 % bootstrap interval over the functions."""
    E, al = A[f"err{d}"], M["dims"][str(d)]["algs"]
    R = np.array([rankdata(v) for v in np.round(stats.clean(E).mean(2), 8).T])
    i = np.random.default_rng(1).integers(len(R), size=(10000, len(R)))
    return al, R.mean(0), np.percentile(R[i].mean(1), [2.5, 97.5], axis=0)


def ranks():
    A, M = load()
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 3.3), layout="constrained")
    for ax, d in zip(axes, (10, 30, 50)):
        al, m, ci = rank_table(A, M, d)
        o = np.argsort(m)
        for y, k in enumerate(o):
            c = COLOR.get(al[k], MUTED)
            ax.plot(ci[:, k], [y, y], color=c, lw=2)
            ax.plot(m[k], y, SHAPE.get(al[k], "o"), color=c, ms=6.5, mfc="white" if al[k] == "aghoa2c" else c, mew=1.5)
        ax.set(yticks=range(len(o)), yticklabels=[NAME[al[k]] for k in o], ylim=(len(o) - .5, -.5), xlabel="average rank",
               title=f"d = {d}, {A[f'err{d}'].shape[2]} runs")
        ax.set_xticks(range(1, len(al) + 1, 1 if len(al) < 8 else 2))
        ax.grid(axis="x", color=LINE, lw=.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0)
    return fig


def tests():
    _, M = load()
    who, dims = ["lsrtde", "jso", "lshade", "ipop"], (10, 30, 50)
    fig, axes = plt.subplots(1, 3, figsize=(WIDTH, 1.95), sharey=True, layout="constrained")
    for ax, d in zip(axes, dims):
        left = np.zeros(4)
        for j, (col, tc) in enumerate((("#1D7F58", "white"), ("#D3DBD7", INK), ("#B3303A", "white"))):
            v = np.array([M["dims"][str(d)]["compare"][a]["holm"][j] for a in who])
            ax.barh(range(4), v, left=left, color=col, edgecolor="white", height=.72, label=("better", "no difference shown", "worse")[j])
            for y, (n, x) in enumerate(zip(v, left)):
                if n:
                    ax.text(x + n / 2, y, n, ha="center", va="center", color=tc, fontsize=8)
            left += v
        ax.set(yticks=range(4), yticklabels=[NAME[a] for a in who], ylim=(3.5, -.5), xlim=(0, 29), xlabel="functions", title=f"d = {d}")
        ax.tick_params(axis="y", length=0)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=3)
    return fig


def convergence(fs=(5, 10, 13, 17), d=10):
    A, M = load()
    al, x = M["dims"][str(d)]["algs"], (2 * np.arange(100) + 2) / 200
    fig, axes = plt.subplots(1, 4, figsize=(WIDTH, 2.5), layout="constrained", sharex=True)
    for ax, f in zip(axes, fs):
        j = M["functions"].index(f)
        for a, ls in (("ipop", "-."), ("jso", ":"), ("lsrtde", "--"), ("aghoa2", "-")):
            q = np.maximum(A[f"cur{d}"][al.index(a), j], 1e-8)
            if a == "aghoa2":
                ax.fill_between(x, q[0], q[2], color=COLOR[a], alpha=.14, lw=0)
            ax.plot(x, q[1], color=COLOR[a], ls=ls, lw=2.2 if a == "aghoa2" else 1.5, label=NAME[a])
        ax.axvline(np.median(A[f"tau{d}"][j]), color=INK, lw=.8, ls=(0, (1, 2)))
        ax.set(yscale="log", title=f"$f_{{{f}}}$", xticks=[0, .5, 1], xticklabels=["0", "50 %", "100 %"], xlim=(0, 1.04), xlabel="budget used")
    axes[0].set_ylabel("error")
    h, n = axes[0].get_legend_handles_labels()
    fig.legend(h[::-1], n[::-1], loc="outside lower center", ncols=4, handlelength=2.8)
    return fig


FIGURES = dict(phases=phases, theory=theory, ranks=ranks, tests=tests, convergence=convergence)

if __name__ == "__main__":
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    style()
    for name, draw in FIGURES.items():
        fig = draw()
        fig.savefig(out / f"{name}.png")
        plt.close(fig)
        Image.open(out / f"{name}.png").convert("RGB").quantize(200, dither=0).save(out / f"{name}.png", optimize=True)
        print("docs/images/" + name + ".png")
