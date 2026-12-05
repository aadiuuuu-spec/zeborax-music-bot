# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


from collections import defaultdict, deque
from typing import Union

from ._dataclass import Media, Track

MediaItem = Union[Media, Track]


class Queue:
    def __init__(self):
        self.queues: dict[int, deque[MediaItem]] = defaultdict(deque)
        self.played: dict[int, deque[str]] = defaultdict(lambda: deque(maxlen=50))

    def add(self, chat_id: int, item: MediaItem) -> int:
        """Add an item to the queue and return its position (1-based)."""
        self.queues[chat_id].append(item)
        return len(self.queues[chat_id]) - 1

    def check_item(self, chat_id: int, item_id: str) -> tuple[int, MediaItem | None]:
        """Check if an item with the given ID exists in the queue."""
        pos, track = next(
            (
                (i, track)
                for i, track in enumerate(list(self.queues[chat_id]))
                if track.id == item_id
            ),
            (-1, None),
        )
        return pos, track

    def force_add(
        self, chat_id: int, item: MediaItem, remove: int | bool = False
    ) -> None:
        """Replace the currently playing item with a new one."""
        self.remove_current(chat_id)
        self.queues[chat_id].appendleft(item)
        if remove:
            self.queues[chat_id].rotate(-remove)
            self.queues[chat_id].popleft()
            self.queues[chat_id].rotate(remove)

    def get_current(self, chat_id: int) -> MediaItem | None:
        """Return the currently playing item (first in queue), if any."""
        return self.queues[chat_id][0] if self.queues[chat_id] else None

    def get_next(self, chat_id: int, check: bool = False) -> MediaItem | None:
        """Remove current item and return the next one, or None if empty."""
        if not self.queues[chat_id]:
            return None
        if check:
            return self.queues[chat_id][1] if len(self.queues[chat_id]) > 1 else None

        self.queues[chat_id].popleft()
        return self.queues[chat_id][0] if self.queues[chat_id] else None

    def get_queue(self, chat_id: int) -> list[MediaItem]:
        """Return the full queue including the currently playing item."""
        return list(self.queues[chat_id])

    def remove_current(self, chat_id: int) -> None:
        """Remove the currently playing item only (if exists)."""
        if self.queues[chat_id]:
            self.queues[chat_id].popleft()

    def remember_played(self, chat_id: int, item_id: str | None) -> None:
        """Remember recently played IDs to prevent autoplay repeats."""
        if item_id:
            history = self.played[chat_id]
            if item_id in history:
                history.remove(item_id)
            history.append(item_id)

    def recent_ids(self, chat_id: int) -> set[str]:
        """Return IDs from the recent-play history (last 50 tracks)."""
        return set(self.played[chat_id])

    def shuffle_upcoming(self, chat_id: int) -> int:
        """Shuffle upcoming tracks while keeping the current track first."""
        from random import shuffle

        items = list(self.queues[chat_id])
        if len(items) <= 2:
            return 0
        current = items[0]
        upcoming = items[1:]
        shuffle(upcoming)
        self.queues[chat_id].clear()
        self.queues[chat_id].append(current)
        self.queues[chat_id].extend(upcoming)
        return len(upcoming)

    def clear_upcoming(self, chat_id: int) -> int:
        """Clear upcoming tracks without interrupting the current track."""
        items = self.queues[chat_id]
        if len(items) <= 1:
            return 0
        current = items[0]
        removed = len(items) - 1
        self.queues[chat_id].clear()
        self.queues[chat_id].append(current)
        return removed

    def clear(self, chat_id: int) -> None:
        """Clear the queue and its recent-play history."""
        self.queues[chat_id].clear()
        self.played.pop(chat_id, None)
