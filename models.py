from dataclasses import dataclass
from typing import List

@dataclass
class Note:
    freq: float
    duration: float
    waveform: str
    start_time: float = 0.0

@dataclass
class Sequence:
    notes: List[Note]

@dataclass
class AudioData:
    frames: List[bytes]
    sample_rate: int = 44100

@dataclass
class Settings:
    volume: float
    effect: str
    theme: str