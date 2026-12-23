# SPDX-License-Identifier: MIT
"""Unit tests for collect_pull_requests return count and empty-PR logging."""
import importlib
import sys
import types
from unittest.mock import Mock

import pytest


@pytest.mark.unit
@pytest.mark.parametrize(
    "prs, expected_count, expect_no_pr_log",
    [
        ([{"number": 1}, {"number": 2}], 2, False),
        ([], 0, True),
    ],
)
def test_collect_pull_requests_return_count(monkeypatch, caplog, prs, expected_count, expect_no_pr_log):
    """collect_pull_requests returns the collected count and only logs no PRs when empty."""
    celery_stub = types.ModuleType("collectoss.tasks.init.celery_app")
    celery_stub.celery_app = Mock(task=lambda *a, **kw: (lambda fn: fn))
    celery_stub.CoreRepoCollectionTask = object
    celery_stub.SecondaryRepoCollectionTask = object
    monkeypatch.setitem(sys.modules, "collectoss.tasks.init.celery_app", celery_stub)
    monkeypatch.delitem(sys.modules, "collectoss.tasks.github.pull_requests.tasks", raising=False)

    pr_tasks = importlib.import_module("collectoss.tasks.github.pull_requests.tasks")

    mock_manifest = Mock()
    mock_manifest.__enter__ = Mock(return_value=mock_manifest)
    mock_manifest.__exit__ = Mock(return_value=False)
    mock_manifest.db_session.session.query.return_value.filter.return_value.one.return_value.repo_id = 1

    monkeypatch.setattr(pr_tasks, "GithubTaskManifest", lambda _logger: mock_manifest)
    monkeypatch.setattr(pr_tasks, "get_batch_size", lambda: 10)
    monkeypatch.setattr(pr_tasks, "retrieve_all_pr_data", lambda *_args: iter(prs))
    monkeypatch.setattr(pr_tasks, "process_pull_requests", Mock())

    task_fn = getattr(pr_tasks.collect_pull_requests, "run", pr_tasks.collect_pull_requests)
    with caplog.at_level("DEBUG", logger=pr_tasks.collect_pull_requests.__name__):
        result = task_fn("https://github.com/owner/repo", True)

    assert result == expected_count
    assert ("has no pull requests" in caplog.text) is expect_no_pr_log
