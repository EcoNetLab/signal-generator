"""Sine and sine-mixture signal generation for driving an amplifier."""

from .generate import render_mix, render_tone
from .limits import SAMPLE_RATE, SignalError
from .tone import Tone

__all__ = ["SAMPLE_RATE", "SignalError", "Tone", "render_mix", "render_tone"]
