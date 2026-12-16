pytest-fail-on-skip
===================

Install with ``uv pip install pytest-fail-on-skip``.
By default, any skipped test or module fails the session.
Expected failures are excluded.

To allow skips in specific files or directories, add this to ``pyproject.toml``::

    [tool.pytest]
    allow_skip = ["tests/test_posix.py", "tests/optional"]

Paths must exist under pytest's root directory.
The summary lists each unexpected skip once, even with pytest-xdist.
If a test skips unexpectedly, the plugin changes exit code 0 to 1 and preserves other exit codes.

Comparison with pytest-error-for-skips
--------------------------------------

`pytest-error-for-skips 2.0.2 <https://pypi.org/project/pytest-error-for-skips/2.0.2/>`_ turns runtime skips across the suite into individual failures.
``pytest-fail-on-skip`` preserves skip counts and also detects collection skips.
