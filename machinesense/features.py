"""Turn a recording into numbers a detector can compare."""

import librosa
import numpy as np
import soundfile as sf

RATE = 16000
FRAME = 1024  # 64 ms, with half of it overlapping the next frame: same as the DCASE baseline
HOP = 512
MAX_SECONDS = 10  # the length of every recording the detector learned from. Longer ones come out stranger
# Which percentile of the loudness counts for machines that move in bursts. A valve clicks for only 0.3 to
# 0.5 seconds of a clip. The 99th percentile skips the loudest 0.1 seconds, so a short bang doesn't count
BURSTY = {"slider": 95, "valve": 99}
MEL = librosa.filters.mel(sr=RATE, n_fft=FRAME, n_mels=128)


def load_clip(file):
    """Read the first 10 seconds of a sound file as mono at 16 kHz."""
    with sf.SoundFile(file) as f:
        # A small compressed upload can unpack into gigabytes, so cap what we read
        frames = min(MAX_SECONDS * f.samplerate, 20_000_000 // f.channels)
        audio, rate = f.read(frames, dtype="float32", always_2d=True), f.samplerate
    audio = audio.mean(axis=1)
    if not np.isfinite(audio).all():
        raise ValueError("Clip contains invalid samples")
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
        return np.percentile(bands, BURSTY[machine_type], axis=1)
    return bands.mean(axis=1)


def biggest_difference(clip, normal, spread, width=16):
    """Where a clip differs most from a normal one: (lowest Hz, highest Hz, dB louder).

    The dB is for the tone that stands out most. An average would hide it, because
    some tones there can be louder while others are quieter.
    """
    difference = clip - normal
    unusual = (difference / spread) ** 2
    start = np.convolve(unusual, np.ones(width), mode="valid").argmax()
    peak = start + unusual[start : start + width].argmax()
    edges = librosa.mel_frequencies(n_mels=len(MEL) + 2, fmax=RATE / 2)
    return edges[start], edges[start + width + 1], difference[peak]
