# Security

## Supported version

Only the latest release receives fixes.

## Report a vulnerability

Please do not open a public issue. Use **Security → Report a vulnerability** on the repository page, which sends a private report to the maintainer.

## What to know when you run the app

- The server listens on `127.0.0.1` and is reachable only from your own computer. It has no login. With `--host 0.0.0.0` everyone in the network can start computations on it.
- Formulas on the Simulate page are read by a small parser that allows arithmetic, a fixed list of functions and indices. They are not run as Python code. A way around this parser is a vulnerability.
- The Replicate page can compile the C++ files in `native/` with the compiler of your computer.
