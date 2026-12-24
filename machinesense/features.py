"""Turn a recording into numbers a detector can compare."""

import librosa
import numpy as np
import soundfile as sf

RATE = 16000
FRAME = 1024  # 64 ms, with half of it overlapping the next frame: same as the DCASE baseline
HOP = 512
BURSTY = {"slider", "valve"}
MEL = librosa.filters.mel(sr=RATE, n_fft=FRAME, n_mels=128)


def load_clip(file):
    """Read a sound file as mono at 16 kHz."""
    audio, rate = sf.read(file, dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    return audio if rate == RATE else librosa.resample(audio, orig_sr=rate, target_sr=RATE)


def log_mel(audio):
    """Loudness in dB of 128 tone bands over time, shape (128, frames)."""
    if len(audio) < FRAME:
        raise ValueError(f"Clip is too short: {len(audio)} samples, need at least {FRAME}")
    power = np.abs(librosa.stft(audio, n_fft=FRAME, hop_length=HOP)) ** 2
    return 10 * np.log10(np.maximum(MEL @ power, 1e-10))


def fingerprint(audio, machine_type):
    """One loudness per tone band: 128 numbers.

    Pumps and fans run steadily, so we use the average. Slide rails and valves move in
    bursts that an average would hide, so we use their loud moments. Chosen on the tune clips.
    """
    bands = log_mel(audio)
    if machine_type in BURSTY:
        return np.percentile(bands, 95, axis=1)
    return bands.mean(axis=1)
