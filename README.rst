pytest-fail-on-skip
===================

Fail pytest when tests skip in selected files or directories.

Install with ``uv pip install pytest-fail-on-skip``.

To require integration tests to run while allowing unit tests to skip, add this to ``pyproject.toml``::

    [tool.pytest]
    fail_on_skip = ["tests/integration"]

Or run ``pytest --fail-on-skip=tests/integration``.
Repeat the option to add paths to the configured list.
Paths are relative to pytest's root directory.
Use ``.`` for the entire suite.

The summary lists each matching node ID once, even with pytest-xdist.
Expected failures are excluded.
A matching skip changes exit code 0 to 1 and preserves other exit codes.

Comparison with pytest-error-for-skips
--------------------------------------

`pytest-error-for-skips 2.0.2 <https://pypi.org/project/pytest-error-for-skips/2.0.2/>`_ turns runtime skips across the suite into individual failures.
``pytest-fail-on-skip`` preserves skip counts and fails the session for selected paths, including collection skips.
