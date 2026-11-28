"""Pure RAM delta arithmetic. No discovery, OS calls, logging, or persistence."""
from dataclasses import dataclass
from .interfaces import Sample

def format_bytes(value):
    for unit in ('B', 'KB', 'MB', 'GB', 'TB', 'PB'):
        if abs(value) < 1000 or unit == 'PB':
            return f'{value:.2f} {unit}'
        value /= 1000

@dataclass
class Reading:
    sample: Sample
    read_delta: int
    write_delta: int
    read_speed: float
    write_speed: float
    tracked_seconds: float = 0.0

class Monitor:
    def __init__(self):
        self.previous = {}

    def update(self, samples, now):
        result = []
        current = {}
        for sample in samples:
            key = sample.disk.serial
            old = self.previous.get(key)
            dr = dw = 0
            elapsed = 0
            valid = False
            if old:
                prior, timestamp = old
                elapsed = now - timestamp
                if (sample.epoch == prior.epoch and sample.disk.index == prior.disk.index
                        and elapsed > 0 and sample.read >= prior.read and sample.write >= prior.write):
                    dr, dw = sample.read - prior.read, sample.write - prior.write
                    valid = True
            # Long gaps retain observed bytes but suppress misleading instantaneous speed.
            speed = valid and 0 < elapsed <= 5
            result.append(Reading(sample, dr, dw, dr / elapsed if speed else 0,
                                  dw / elapsed if speed else 0, elapsed if speed else 0))
            current[key] = (sample, now)
        self.previous = current
        return result
