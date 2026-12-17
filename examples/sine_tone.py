"""Play a single sine, then a two-tone mixture, on the default audio output.

Run with: python examples/sine_tone.py
"""

from signalgen import SAMPLE_RATE, Tone, render_mix, render_tone
from signalgen.export import write_wav
from signalgen.playback import play

# Single 250 Hz tone, 5 s, peak 0.08 of full scale (the default limit is 0.1).
tone = render_tone(250, duration=5.0, amplitude=0.08)
play(tone, SAMPLE_RATE)

# 50 Hz + 120 Hz mixture, scaled so its peak equals the configured limit.
mix = render_mix([Tone(50, 0.5), Tone(120, 0.3, phase=90)], duration=5.0, normalize=True)
write_wav("mix-50-120Hz.wav", mix)
play(mix, SAMPLE_RATE)
