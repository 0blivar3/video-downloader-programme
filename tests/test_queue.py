from __future__ import annotations

import pytest

from vidra.queue import DownloadTask, QueueManager, TaskStatus


def make_task(url="https://example.com/video"):
    return DownloadTask(url, "/downloads", "video", "best", "mp3")


def test_queue_runs_tasks_in_fifo_order():
    queue = QueueManager()
    first = queue.add(make_task())
    second = queue.add(make_task("https://example.com/second"))

    assert queue.next_queued() is first
    queue.start(first.id)
    assert queue.next_queued() is second
    queue.complete(first.id)
    assert queue.next_queued() is second


def test_task_state_transitions_are_validated():
    queue = QueueManager()
    task = queue.add(make_task())
    queue.pause(task.id)
    assert task.status == TaskStatus.PAUSED
    queue.resume(task.id)
    queue.start(task.id)
    with pytest.raises(ValueError):
        queue.pause(task.id)
    queue.cancel(task.id)
    assert task.status == TaskStatus.CANCELLED


def test_retry_resets_failed_task_without_losing_attempt_count():
    queue = QueueManager()
    task = queue.add(make_task())
    queue.start(task.id)
    queue.fail(task.id, "network error")
    queue.retry(task.id)

    assert task.status == TaskStatus.QUEUED
    assert task.attempts == 1
    assert task.error == ""


def test_only_failed_or_cancelled_tasks_can_be_retried():
    queue = QueueManager()
    task = queue.add(make_task())
    with pytest.raises(ValueError):
        queue.retry(task.id)
    queue.start(task.id)
    queue.complete(task.id)
    with pytest.raises(ValueError):
        queue.retry(task.id)


def test_running_task_cannot_be_removed_and_history_can_be_cleared():
    queue = QueueManager()
    task = queue.add(make_task())
    queue.start(task.id)
    with pytest.raises(ValueError):
        queue.remove(task.id)
    queue.complete(task.id)
    assert queue.clear_history() == 1
    assert queue.tasks == []


def test_duplicate_task_ids_are_rejected():
    queue = QueueManager()
    task = queue.add(make_task())
    duplicate = make_task()
    duplicate.id = task.id
    with pytest.raises(ValueError):
        queue.add(duplicate)



def test_queued_tasks_can_be_reordered_without_moving_history():
    queue = QueueManager()
    first = queue.add(make_task("https://example.com/first"))
    second = queue.add(make_task("https://example.com/second"))
    third = queue.add(make_task("https://example.com/third"))
    queue.start(first.id)
    queue.complete(first.id)

    assert queue.move(third.id, -1)
    assert queue.next_queued() is third
    assert not queue.move(third.id, -1)
    assert queue.next_queued() is third
    assert not queue.move(second.id, 1)
