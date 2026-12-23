# Contributing

Set up, from the project folder:

```bash
pip install -e ".[dev,docs]"
```

Before sending a change:

```bash
python -m pytest
python -m pyflakes circuit_diagram/*.py tests figures docs_hooks.py
mkdocs build --strict
```

- **A bug fix brings a test** that fails without it.
- **A change to a drawing** is something to look at: run `python figures/build.py`
  before and after, and open `out/index.html`. If you changed a symbol on purpose,
  store its new shape with `python tests/test_shapes.py`.
- **A change to what a user writes or sees** changes its page in `docs/` as well.
- **`circuit_diagram/_engine/` is a copy** of another project and is not edited here.

How it all fits together: [docs/architecture.md](docs/architecture.md) and
[docs/development.md](docs/development.md).
