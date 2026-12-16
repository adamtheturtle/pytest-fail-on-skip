"""Fail pytest on unexpected skips."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TypeGuard

import pytest


def pytest_addoption(parser: pytest.Parser, /) -> None:
    """Register paths where skips are allowed."""
    parser.addini(
        name="allow_skip",
        help="Root-relative files and directories where skips are allowed.",
        type="linelist",
    )


def _is_list(value: object, /) -> TypeGuard[list[object]]:
    """Narrow the untyped result of pytest's configuration lookup.

    Args:
        value: The parsed configuration value.

    Returns:
        Whether the value is a list.
    """
    return isinstance(value, list)


def pytest_configure(config: pytest.Config, /) -> None:
    """Collect reports on the controller only.

    Args:
        config: The active pytest configuration.

    Raises:
        pytest.UsageError: A configured path is outside the root or missing.
    """
    configured: object = config.getini(name="allow_skip")
    if (
        # xdist's is_xdist_worker checks this attribute but requires a
        # request or session. This hook receives only Config.
        # https://github.com/pytest-dev/pytest-xdist/blob/eae98fc024afc71960898c68f69fd5f39d6662e1/src/xdist/plugin.py#L459-L466
        hasattr(config, "workerinput") or not _is_list(configured)
    ):
        return
    allowed: set[PurePosixPath] = set()
    for path in map(str, configured):
        relative = Path(path)
        if (
            not bool(path)
            or bool(relative.anchor)
            or ".." in relative.parts
            or not (config.rootpath / relative).exists()
        ):
            message = f"Invalid allow_skip path under rootdir: {path!r}"
            raise pytest.UsageError(message)
        allowed.add(PurePosixPath(relative.as_posix()))
    _ = config.pluginmanager.register(
        plugin=_SkipCheck(allowed=allowed, skipped=set())
    )


@dataclass(eq=False, kw_only=True)
class _SkipCheck:
    """Track unexpected node IDs for a single pytest session."""

    allowed: set[PurePosixPath]
    skipped: set[str]

    def _record(
        self, *, report: pytest.TestReport | pytest.CollectReport
    ) -> None:
        """Match the path before the test name and parameter IDs."""
        # pytest recommends hasattr because ordinary skips lack wasxfail.
        # https://github.com/pytest-dev/pytest/blob/ae1d0ff57b8bd4252da9ade7353523ac0ac73281/src/_pytest/reports.py#L333-L335
        if report.skipped and not hasattr(report, "wasxfail"):
            path = PurePosixPath(report.nodeid.partition("::")[0])
            if path not in self.allowed and self.allowed.isdisjoint(
                path.parents
            ):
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
