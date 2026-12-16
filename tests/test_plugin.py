"""Exercise the installed plugin in isolated pytest sessions."""

import pytest


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_paths(*, pytester: pytest.Pytester, workers: str) -> None:
    """Report matching IDs once across paths and workers."""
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
    sibling = pytester.mkdir(name="integration_extra")
    _ = (sibling / "test_unit.py").write_text(
        data='import pytest\ndef test_unit(): pytest.skip("optional")',
        encoding="utf-8",
    )
    _ = pytester.makepyfile(
        test_module='import pytest\npytest.skip("x", allow_module_level=True)'
    )
    result = pytester.runpytest(
        "-q",
        "-n",
        workers,
        "--fail-on-skip=integration",
        "--fail-on-skip=integration/test_gold.py",
        "--fail-on-skip=test_module.py",
    )
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.assert_outcomes(skipped=4, xfailed=1)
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


@pytest.mark.parametrize(
    argnames="options", argvalues=[[], ["--fail-on-skip=test_expected.py"]]
)
def test_allowed(*, pytester: pytest.Pytester, options: list[str]) -> None:
    """Leave other skips and expected failures alone."""
    _ = pytester.makepyfile(
        test_expected='import pytest\ndef test_x(): pytest.xfail("pending")',
        test_unit='import pytest\ndef test_skip(): pytest.skip("optional")',
    )
    result = pytester.runpytest(*options)
    assert result.ret == pytest.ExitCode.OK
    assert "Unexpected skips" not in result.stdout.str()


def test_invalid_path(*, pytester: pytest.Pytester) -> None:
    """Report an invalid path as a usage error."""
    result = pytester.runpytest("--fail-on-skip=missing")
    assert result.ret == pytest.ExitCode.USAGE_ERROR


def test_collection_error(*, pytester: pytest.Pytester) -> None:
    """Keep a collection error even with an unexpected module skip."""
    _ = pytester.makepyfile(
        test_error="raise ValueError",
        test_skip='import pytest\npytest.skip("x", allow_module_level=True)',
    )
    result = pytester.runpytest("--fail-on-skip=.")
    assert result.ret == pytest.ExitCode.INTERRUPTED
    result.stdout.fnmatch_lines(lines2=["*Unexpected skips*", "test_skip.py"])


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_module_skip(*, pytester: pytest.Pytester, workers: str) -> None:
    """A collection skip alone can fail an otherwise successful run."""
    _ = pytester.makepyfile(
        test_success="def test_ok(): pass",
        test_skip='import pytest\npytest.skip("x", allow_module_level=True)',
    )
    result = pytester.runpytest("-n", workers, "--fail-on-skip=.")
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.stdout.fnmatch_lines(lines2=["*Unexpected skips*", "test_skip.py"])


@pytest.mark.parametrize(argnames="workers", argvalues=["0", "2"])
def test_configuration(*, pytester: pytest.Pytester, workers: str) -> None:
    """Combine root-relative TOML paths with additional CLI paths."""
    _ = (pytester.path / "pyproject.toml").write_text(
        data='[tool.pytest]\nfail_on_skip = ["test_one.py", "test_two.py"]\n',
        encoding="utf-8",
    )
    skip = 'import pytest\ndef test_case(): pytest.skip("optional")'
    _ = pytester.makepyfile(test_one=skip, test_two=skip, test_three=skip)
    result = pytester.runpytest("-q", "-n", workers)
    assert result.ret == pytest.ExitCode.TESTS_FAILED
    result.stdout.fnmatch_lines(
        lines2=[
            "*Unexpected skips*",
            "test_one.py::test_case",
            "test_two.py::test_case",
        ]
    )
    assert "test_three.py::test_case" not in result.stdout.str()
    extended = pytester.runpytest(
        "-q", "-n", workers, "--fail-on-skip=test_three.py"
    )
    extended.stdout.fnmatch_lines(
        lines2=[
            "*Unexpected skips*",
            "test_one.py::test_case",
            "test_three.py::test_case",
            "test_two.py::test_case",
        ]
    )
