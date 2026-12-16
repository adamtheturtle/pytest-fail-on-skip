"""Exercise the installed plugin in isolated pytest sessions."""

import pytest


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_paths(*, pytester: pytest.Pytester, workers: str) -> None:
    """Fail on all unexpected skips by default, even across workers."""
    integration = pytester.mkdir(name="integration")
    _ = (integration / "test_gold.py").write_text(
        data="""import pytest

@pytest.mark.parametrize("language", ["rust", "go"])
def test_render(language):
    pytest.skip("compiler unavailable")

def test_expected():
    pytest.xfail("pending")
""",
        encoding="utf-8",
    )
    _ = pytester.makepyfile(
        test_module='import pytest\npytest.skip("x", allow_module_level=True)'
    )
    result = pytester.runpytest("-q", "-n", workers)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(skipped=3, xfailed=1)
    summary = result.stdout.str().split(sep="Unexpected skips")[-1]
    assert [
        line
        for line in summary.splitlines()
        if line.endswith((".py", "]")) or "::" in line
    ] == [
        "integration/test_gold.py::test_render[go]",
        "integration/test_gold.py::test_render[rust]",
        "test_module.py",
    ]


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_allowed(*, pytester: pytest.Pytester, workers: str) -> None:
    """Allow runtime and collection skips without hiding expected failures."""
    _ = (pytester.path / "pyproject.toml").write_text(
        data='[tool.pytest]\nallow_skip = ["test_unit.py", "optional"]\n',
        encoding="utf-8",
    )
    optional = pytester.mkdir(name="optional")
    _ = (optional / "test_module.py").write_text(
        data='import pytest\npytest.skip("x", allow_module_level=True)',
        encoding="utf-8",
    )
    _ = pytester.makepyfile(
        test_expected='import pytest\ndef test_x(): pytest.xfail("pending")',
        test_unit='import pytest\ndef test_skip(): pytest.skip("optional")',
    )
    result = pytester.runpytest("-n", workers)
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(skipped=2, xfailed=1)
    assert "Unexpected skips" not in result.stdout.str()


@pytest.mark.parametrize(argnames="path", argvalues=["missing", ".."])
def test_invalid_path(*, pytester: pytest.Pytester, path: str) -> None:
    """Report a missing or out-of-root path as a usage error."""
    _ = (pytester.path / "pyproject.toml").write_text(
        data=f'[tool.pytest]\nallow_skip = ["{path}"]\n',
        encoding="utf-8",
    )
    result = pytester.runpytest()
    assert result.ret == pytest.ExitCode.USAGE_ERROR
    result.stderr.fnmatch_lines(lines2=["*Invalid allow_skip path*"])


def test_collection_error(*, pytester: pytest.Pytester) -> None:
    """Keep a collection error even with an unexpected module skip."""
    _ = pytester.makepyfile(
        test_error="raise ValueError",
        test_skip='import pytest\npytest.skip("x", allow_module_level=True)',
    )
    result = pytester.runpytest()
    assert result.ret == pytest.ExitCode.INTERRUPTED
    result.stdout.fnmatch_lines(lines2=["*Unexpected skips*", "test_skip.py"])


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_module_skip(*, pytester: pytest.Pytester, workers: str) -> None:
    """A collection skip alone can fail an otherwise successful run."""
    _ = pytester.makepyfile(
        test_success="def test_ok(): pass",
        test_skip='import pytest\npytest.skip("x", allow_module_level=True)',
    )
    result = pytester.runpytest("-n", workers)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.stdout.fnmatch_lines(lines2=["*Unexpected skips*", "test_skip.py"])


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_configuration(*, pytester: pytest.Pytester, workers: str) -> None:
    """A directory exception leaves similarly named siblings protected."""
    _ = (pytester.path / "pyproject.toml").write_text(
        data='[tool.pytest]\nallow_skip = ["optional"]\n',
        encoding="utf-8",
    )
    for name in ("optional", "optional_extra"):
        directory = pytester.mkdir(name=name)
        _ = (directory / f"test_{name}.py").write_text(
            data='import pytest\ndef test_case(): pytest.skip("optional")',
            encoding="utf-8",
        )
    result = pytester.runpytest("-q", "-n", workers)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(skipped=2)
    result.stdout.fnmatch_lines(
        lines2=[
            "*Unexpected skips*",
            "optional_extra/test_optional_extra.py::test_case",
        ]
    )
    assert "optional/test_optional.py::test_case" not in result.stdout.str()


def test_worker_leaves_exit_status_to_controller(
    *, pytester: pytest.Pytester
) -> None:
    """Exercise the worker configuration hook in the current process."""
    _ = pytester.makeconftest(
        source="""import pytest

@pytest.hookimpl(tryfirst=True)
def pytest_configure(config):
    config.workerinput = {}
"""
    )
    _ = pytester.makepyfile(
        test_unit='import pytest\ndef test_skip(): pytest.skip("optional")',
    )
    result = pytester.runpytest("-p", "no:xdist")
    assert result.ret == pytest.ExitCode.OK
    result.assert_outcomes(skipped=1)
