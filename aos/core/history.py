"""Optional diagnostics. Delivery never reads this store."""

import sqlite3
from contextlib import closing


class History:
    def __init__(self, path):
        self.path = path
        self.dropped = 0

    def record(self, event: str, outcome: str):
        if self.path is None:
            return
        try:
            with closing(sqlite3.connect(self.path, timeout=0)) as log, log:
                log.execute("CREATE TABLE IF NOT EXISTS event(kind TEXT, outcome TEXT)")
                log.execute("INSERT INTO event VALUES(?,?)", (event, outcome))
        except sqlite3.Error:
            self.dropped += 1
