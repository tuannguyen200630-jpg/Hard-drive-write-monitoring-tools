from abc import ABC, abstractmethod
from dataclasses import dataclass


class Notice:
    def __init__(self, key, **values):
        self.key = key
        self.values = values

    def __str__(self):
        return f'{self.key}: {self.values}' if self.values else self.key

@dataclass(frozen=True)
class Disk:
    index: int
    serial: str
    model: str
    kind: str
    volumes: str
    capacity_bytes: int = 0

@dataclass(frozen=True)
class Sample:
    disk: Disk
    read: int
    write: int
    epoch: int = 0

class DiskProvider(ABC):
    @abstractmethod
    def sample(self) -> list[Sample]: ...
