"""Index placement and the per-index locks.

The engine builds a missing or stale index inside a read. Two viewers building
one index at once is unsafe: dftracer-utils 0.1.0 drops one of the writes ("a
copy change publishes a copy that is not being built"), and with different file
sets a 0.1.1 development build hangs. So reads on one index are serialized while
distinct indexes keep reading in parallel.
"""

from __future__ import annotations

import hashlib
import os
import threading


def _index_path_for(index_dir: str, key: str) -> str:
    """One index directory per unit that a viewer reads on its own.

    Viewers on separate directories never build the same index, so they can be
    read next to each other without waiting for a shared lock.
    """
    if not index_dir:
        return ""
    digest = hashlib.sha1(key.encode()).hexdigest()[:12]
    return os.path.join(index_dir, f"idx-{digest}")


_DB_LOCKS: dict[str, threading.RLock] = {}
_DB_LOCKS_GUARD = threading.Lock()


def _db_lock(index_path: str) -> threading.RLock:
    """The lock for one index, shared by every viewer that opens it.

    A run trace and the union of runs both index the same file, so they can hold
    two viewers on one index; they take the same lock for it, and distinct
    indexes never wait for each other.
    """
    with _DB_LOCKS_GUARD:
        lock = _DB_LOCKS.get(index_path)
        if lock is None:
            lock = _DB_LOCKS[index_path] = threading.RLock()
        return lock
