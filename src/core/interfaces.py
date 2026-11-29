from abc import ABC, abstractmethod
from dataclasses import dataclass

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
