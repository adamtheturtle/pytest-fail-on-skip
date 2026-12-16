"""Fail pytest on unexpected skips in selected paths."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol, TypeGuard, runtime_checkable

import pytest


@runtime_checkable
class _XdistWorkerConfig(Protocol):
    """Identify workers by the attribute checked by xdist."""

    # https://github.com/pytest-dev/pytest-xdist/blob/eae98fc024afc71960898c68f69fd5f39d6662e1/src/xdist/plugin.py#L459-L466
    @property
    def workerinput(self) -> object:
        """Input supplied by the xdist controller."""
        ...


@runtime_checkable
class _XfailReport(Protocol):
    """Identify expected failures by the presence of pytest's xfail reason."""

    # https://github.com/pytest-dev/pytest/blob/ae1d0ff57b8bd4252da9ade7353523ac0ac73281/src/_pytest/reports.py#L333-L335
    @property
    def wasxfail(self) -> str:
        """Reason the test was expected to fail."""
        ...


def _is_xdist_worker(config: object, /) -> bool:
    """Check for worker input added dynamically by xdist.

    Args:
        config: The active pytest configuration.

    Returns:
        Whether this process is an xdist worker.
    """
    return isinstance(config, _XdistWorkerConfig)


def pytest_addoption(parser: pytest.Parser, /) -> None:
    """Register a repeatable path relative to pytest's root."""
    parser.addini(
        name="fail_on_skip",
        help="Root-relative paths where skips fail the session.",
        type="linelist",
    )
    parser.addoption(
        "--fail-on-skip",
        action="append",
        default=[],
        metavar="PATH",
        help="Fail on skips under PATH relative to rootdir. Repeatable.",
    )


def _is_list(value: object, /) -> TypeGuard[list[object]]:
    """Narrow the untyped result of pytest's option lookup.

    Args:
        value: The parsed command-line option.

    Returns:
        Whether the option contains a list.
    """
    return isinstance(value, list)


def pytest_configure(config: pytest.Config, /) -> None:
    """Collect reports on the controller only.

    Args:
        config: The active pytest configuration.

    Raises:
        pytest.UsageError: A selected path is outside the root or missing.
    """
    configured: object = config.getini(name="fail_on_skip")
    options: object = config.getoption(name="fail_on_skip")
    if (
        _is_xdist_worker(config)
        or not _is_list(configured)
        or not _is_list(options)
        or not (bool(configured) or bool(options))
    ):
        return
    paths = [*configured, *options]
    roots: set[PurePosixPath] = set()
    for path in map(str, paths):
        relative = Path(path)
        if (
            not bool(path)
            or bool(relative.anchor)
            or ".." in relative.parts
            or not (config.rootpath / relative).exists()
        ):
            message = f"Invalid --fail-on-skip path under rootdir: {path!r}"
            raise pytest.UsageError(message)
        roots.add(PurePosixPath(relative.as_posix()))
    _ = config.pluginmanager.register(
        plugin=_SkipCheck(roots=roots, skipped=set())
    )


@dataclass(eq=False, kw_only=True)
class _SkipCheck:
    """Track matching node IDs for a single pytest session."""

    roots: set[PurePosixPath]
    skipped: set[str]

    def _record(
        self, *, report: pytest.TestReport | pytest.CollectReport
    ) -> None:
        """Match the path before the test name and parameter IDs."""
        if report.skipped and not isinstance(report, _XfailReport):
            path = PurePosixPath(report.nodeid.partition("::")[0])
            if path in self.roots or not self.roots.isdisjoint(path.parents):
                self.skipped.add(report.nodeid)

    def pytest_collectreport(self, report: pytest.CollectReport, /) -> None:
        """Include modules skipped during collection."""
        self._record(report=report)

    def pytest_runtest_logreport(self, report: pytest.TestReport, /) -> None:
        """Include skips from setup, call and teardown."""
        self._record(report=report)

    def pytest_sessionfinish(self, session: pytest.Session, /) -> None:
        """Preserve any existing failure or interruption."""
        if bool(self.skipped) and session.exitstatus == pytest.ExitCode.OK:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED

    def pytest_terminal_summary(
        self, terminalreporter: pytest.TerminalReporter, /
    ) -> None:
        """Print each matching node ID once in stable order."""
        if bool(self.skipped):
            terminalreporter.write_sep(sep="=", title="Unexpected skips")
            for nodeid in sorted(self.skipped):
                terminalreporter.write_line(line=nodeid)
