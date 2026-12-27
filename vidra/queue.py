"""In-memory download queue and explicit task-state transitions."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4


class TaskStatus(StrEnum):
    QUEUED = "queued"
    DOWNLOADING = "downloading"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class DownloadTask:
    url: str
    folder: str
    mode: str
    quality: str
    audio_format: str
    embed_metadata: bool = True
    embed_thumbnail: bool = False
    write_subtitles: bool = False
    title: str = ""
    id: str = field(default_factory=lambda: uuid4().hex[:10])
    status: TaskStatus = TaskStatus.QUEUED
    attempts: int = 0
    error: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    @property
    def display_name(self) -> str:
        return self.title.strip() or self.url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1] or "Медиафайл"


class QueueManager:
    """Single-worker queue with validated state transitions."""

    MAX_ATTEMPTS = 3
    ACTIVE = {TaskStatus.DOWNLOADING}
    HISTORY = {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}

    def __init__(self):
        self.tasks: list[DownloadTask] = []

    def add(self, task: DownloadTask) -> DownloadTask:
        if any(existing.id == task.id for existing in self.tasks):
            raise ValueError("Задача с таким ID уже существует.")
        self.tasks.append(task)
        return task

    def get(self, task_id: str) -> DownloadTask | None:
        return next((task for task in self.tasks if task.id == task_id), None)

    def next_queued(self) -> DownloadTask | None:
        return next((task for task in self.tasks if task.status == TaskStatus.QUEUED), None)

    def start(self, task_id: str) -> DownloadTask:
        task = self._require(task_id)
        if task.status != TaskStatus.QUEUED:
            raise ValueError(f"Нельзя запустить задачу со статусом {task.status}.")
        task.status = TaskStatus.DOWNLOADING
        task.attempts += 1
        task.error = ""
        return task

    def pause(self, task_id: str) -> DownloadTask:
        task = self._require(task_id)
        if task.status != TaskStatus.QUEUED:
            raise ValueError("Приостановить можно только ожидающую задачу.")
        task.status = TaskStatus.PAUSED
        return task

    def resume(self, task_id: str) -> DownloadTask:
        task = self._require(task_id)
        if task.status != TaskStatus.PAUSED:
            raise ValueError("Возобновить можно только приостановленную задачу.")
        task.status = TaskStatus.QUEUED
        return task

    def complete(self, task_id: str) -> DownloadTask:
        return self._finish(task_id, TaskStatus.COMPLETED)

    def cancel(self, task_id: str) -> DownloadTask:
        return self._finish(task_id, TaskStatus.CANCELLED)

    def fail(self, task_id: str, error: str) -> DownloadTask:
        task = self._finish(task_id, TaskStatus.FAILED)
        task.error = error
        return task

    def retry(self, task_id: str) -> DownloadTask:
        task = self._require(task_id)
        if task.status not in self.HISTORY or task.status == TaskStatus.COMPLETED:
            raise ValueError("Повторить можно только неуспешную или отменённую задачу.")
        task.status = TaskStatus.QUEUED
        task.error = ""
        return task

    def remove(self, task_id: str) -> DownloadTask:
        task = self._require(task_id)
        if task.status == TaskStatus.DOWNLOADING:
            raise ValueError("Нельзя удалить выполняющуюся задачу.")
        self.tasks.remove(task)
        return task

    def can_move(self, task_id: str, direction: int) -> bool:
        if direction not in {-1, 1}:
            return False
        task = self._require(task_id)
        if task.status != TaskStatus.QUEUED:
            return False
        index = self.tasks.index(task) + direction
        while 0 <= index < len(self.tasks):
            if self.tasks[index].status == TaskStatus.QUEUED:
                return True
            index += direction
        return False

    def move(self, task_id: str, direction: int) -> bool:
        """Move a queued task up (-1) or down (+1) among queued tasks."""
        if not self.can_move(task_id, direction):
            return False
        task = self._require(task_id)
        source = self.tasks.index(task)
        target = source + direction
        while self.tasks[target].status != TaskStatus.QUEUED:
            target += direction
        self.tasks[source], self.tasks[target] = self.tasks[target], self.tasks[source]
        return True

    def clear_history(self) -> int:
        before = len(self.tasks)
        self.tasks = [task for task in self.tasks if task.status not in self.HISTORY]
        return before - len(self.tasks)

    def _finish(self, task_id: str, status: TaskStatus) -> DownloadTask:
        task = self._require(task_id)
        if task.status != TaskStatus.DOWNLOADING:
            raise ValueError("Завершить можно только выполняющуюся задачу.")
        task.status = status
        return task

    def _require(self, task_id: str) -> DownloadTask:
        task = self.get(task_id)
        if task is None:
            raise KeyError(task_id)
        return task
