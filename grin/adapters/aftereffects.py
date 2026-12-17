"""Read explicit frame counters from aerender. Ignore incidental numbers in paths."""
import re


class Render:
    total = None

    def read(self, line):
        if not line.startswith("PROGRESS:"):
            return None
        if "Starting composition" in line:
            self.total = None
        duration = re.search(r"Duration:.*\((\d+)\s+Frames?\)", line, re.I)
        if duration:
            self.total = int(duration[1])
            return None
        current = re.match(r"PROGRESS:\s+\d+:\d\d:\d\d[:;]\d+\s+\((\d+)\)", line)
        if current and self.total and 0 < int(current[1]) <= self.total:
            return min(99.9, 100 * int(current[1]) / self.total)
