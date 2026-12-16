pytest-fail-on-skip
===================

Fail a pytest run when a test skips in a file or directory you choose.
For example, you might allow unit tests to skip when a tool is missing but require every integration test to run in CI.

Install with ``uv pip install pytest-fail-on-skip``.
Set the policy in ``pyproject.toml`` to apply it on every run::

    [tool.pytest]
    fail_on_skip = ["tests/integration"]

You can also select paths on the command line::

    pytest -n auto --fail-on-skip=tests/integration

The terminal summary lists each matching node ID once, including
individual parameter values::

    ===================== Unexpected skips =====================
    tests/integration/test_render.py::test_render[go]
    tests/integration/test_render.py::test_render[rust]

Paths are relative to pytest's root directory.
Repeat the option for multiple files or directories.
Use ``--fail-on-skip=.`` for the entire suite.
Command-line paths extend the configured list.
With neither setting, pytest behaves as usual.
The example uses pytest-xdist, which is optional.

The plugin counts skips during collection, setup, execution and teardown while excluding expected failures.
A matching skip changes a successful exit to status 1.
Existing nonzero statuses, including collection errors and no tests collected, are preserved.

Comparison with pytest-error-for-skips
--------------------------------------

`pytest-error-for-skips 2.0.2 <https://pypi.org/project/pytest-error-for-skips/2.0.2/>`_ turns runtime skips across the suite into individual test failures.
It leaves collection skips unchanged.
``pytest-fail-on-skip`` preserves skip counts and fails the session for selected paths, including collection skips.

Development
-----------

Use Python 3.14 and the uv version pinned in ``pyproject.toml``::

    uv sync
    uv run prek install
    uv run prek run --all-files --group fast
    uv run prek run --all-files --group typecheck
    uv run prek run --all-files --group pylint
    uv run coverage run -m pytest -n 0
    uv run coverage report
