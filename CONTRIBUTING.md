# Contributing

Bug reports, questions and pull requests are welcome.

## Report a problem

Open an [issue](https://github.com/damarobe/aghoa-studio/issues) and choose the form for bugs. Your operating system, Python version and browser help most, together with the text from the terminal.

## Set up

```sh
git clone https://github.com/damarobe/aghoa-studio.git
cd aghoa-studio
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-core.txt
python run.py
```

There is no build step for the frontend. Edit a file in `frontend/` and reload the page. Restart the app after changes to Python files; the first start then compiles the changed parts of the engine again.

## Before you open a pull request

```sh
python tests/check.py
python tests/smoke.py
python tests/ui.py        # needs: pip install playwright && playwright install chromium
```

GitHub runs the same checks on Linux, Windows and macOS.

**Changes to the engine** (`backend/engine/`) can change results. Run `python tests/verify_port.py --d 10` and put its output into the pull request. A method that no longer agrees with the stored runs needs new stored runs or a new name.

**A new optimizer** needs four things:

1. a function `run_name(P, s, g, opt)` in `backend/engine/optimizers.py` that calls `ev(P, x)` for each evaluation and stops when `done(P)` is true
2. an entry in `ALGS` in the same file
3. a colour, a line style and a symbol in `STYLE` and `SYMBOL` in `frontend/js/charts.js`
4. a reference to the publication in the pull request

It then appears on the Race page. The Study page only lists methods with stored runs.

## Style

- Python: four spaces, lines up to 120 characters, a docstring where the name does not explain the function.
- JavaScript: plain modules without a framework.
- Text in the app: short sentences, no jargon where a plain word exists.

By contributing you agree that your work is released under [GPL-3.0](LICENSE).
