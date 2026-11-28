"""Deterministic test provider; never selected by the application."""
from .interfaces import DiskProvider

class MockDiskProvider(DiskProvider):
    def __init__(self, frames):
        self.frames = iter(frames)
    def sample(self):
        return next(self.frames)
