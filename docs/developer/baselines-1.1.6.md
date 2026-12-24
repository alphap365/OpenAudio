[Home](../README.md) · [Install](../getting-started/installation.md) · [TUI](../user-guide/tui.md) · [CLI](../user-guide/cli.md) · [Config](../user-guide/configuration.md) · [FAQ](../user-guide/faq.md) · [Developers](architecture.md)

# OpenAudio 1.1.6 baselines

*Recorded before any 1.1.7 structural changes.*

[Docs](../README.md) › Developer › **1.1.6 baselines**

---

These numbers capture the `1.1.6` codebase so later releases can be compared
against a fixed reference. Measurements were taken on Windows with
Python 3.13.18 using `scripts/benchmarks.py`; absolute timings vary by machine,
so compare relative deltas collected the same way.

## Performance

| Metric | 1.1.6 baseline | How it is measured |
| --- | --- | --- |
| CLI startup | 1849.63 ms | Median of 5 runs of `python -m openaudio --version` |
| Package root import | 1837.39 ms | Median of 5 runs of `python -c "import openaudio"` |
| Matcher candidate scoring | 9.331 µs | 2000 scoring iterations for one candidate |
| No-change library rescan | 129.86 ms | Median of 3 rescans over 250 unchanged tracks |

## Tests and coverage

| Metric | 1.1.6 baseline |
| --- | --- |
| Tests passing | 307 |
| 1.1.6 source statements | 7270 |
| Statements covered | 5493 (75.6%) |
| 1.1.6 source missing statements | 1777 |
| Overall run including new untested 1.1.7 modules | 7687 statements, 71.5% |
| `ruff check .` (blocking rules) | Passing |
| `ty check` | Passing, no warnings |
| `ruff format --check src tests` (report-only) | 64 files would reformat |

The test count and coverage were collected with
`pytest --cov=openaudio --cov-report=json` before 1.1.7 integration while the
new `config/`, `domain/`, and `infrastructure/` modules were still untested.
The table reports both the 1.1.6 source-only baseline (7270 statements, 75.6%)
and the full run total (7687 statements, 71.5%). The 1.1.6 test suite itself
is the 307-test baseline. The formatter, expanded Ruff, strict type, and
coverage checks are report-only in 1.1.7–1.1.8 and only become blocking gates
when the roadmap says so.

## Reproducing

```bash
python scripts/benchmarks.py --output .cache/benchmarks-1.1.6.json
python -m pytest --cov=openaudio --cov-report=term-missing
```

---

**← Previous** [🗺️ Version 2 roadmap](v2-roadmap.md) &nbsp;&nbsp;·&nbsp;&nbsp; **Next →** [🧩 Components](components.md)

[🏠 Docs home](../README.md) · [OpenAudio](../../README.md) · [Report an issue](https://github.com/alphap365/openaudio/issues)
