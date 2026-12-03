import time
import numpy as np
import pyaudio

# open audio output
audio_out = pyaudio.PyAudio()

fs = 44100    # sampling rate, Hz, must be integer
duration = 5  # seconds
f = 440.0     # sine frequency, Hz

# generate samples, note conversion to float32 array
samples = (np.sin(2 * np.pi * np.arange(fs * duration) * f / fs)).astype(np.float32)

# check max volume
if float(samples.max()) > 1:
  exit(1)
else:
  print("Maximum volume {:.2f}".format(np.max(samples)))

# convert to bytes sequence
output_bytes = samples.tobytes()

# stream
stream = audio_out.open(
  format = pyaudio.paFloat32,  # in [-1.0, 1.0]
  channels = 1,
  rate = fs,
  output = True
)

# play
start_time = time.time()
stream.write(output_bytes)
print("Played sound for {:.2f} seconds".format(time.time() - start_time))
stream.stop_stream()
stream.close()

# close audio output
audio_out.terminate()
