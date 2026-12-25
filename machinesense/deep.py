"""The two neural detectors. They need PyTorch, which the web demo doesn't install."""

import sys

import numpy as np
import torch
from torch import nn

from machinesense.data import DATA_DIR, describe
from machinesense.features import BURSTY, MEL, RATE, load_clip

BEATS_DIR = DATA_DIR / "beats"
WINDOW = 5  # frames the autoencoder sees at once, same as the DCASE baseline
LAYERS = 6  # of BEATs' 12. Later ones scored worse on the tune clips and take longer


def best_device():
    return "cuda" if torch.cuda.is_available() else "cpu"


class Autoencoder:
    """The DCASE 2020 baseline: squeeze each moment of sound into 8 numbers and rebuild it.

    It practises on normal clips only, so it rebuilds a strange sound badly.
    A clip's score is the average error. Clips are log-mel pictures of shape (frames, 128).
    """

    def __init__(self, epochs=100, batch=512, seed=0, device=None):
        self.epochs, self.batch, self.seed = epochs, batch, seed
        self.device = device or best_device()

    def _windows(self, clips, clip, frame):
        steps = torch.arange(WINDOW, device=self.device)
        return clips[clip[:, None], frame[:, None] + steps].flatten(1).float()

    def fit(self, normal):
        torch.manual_seed(self.seed)
        size = WINDOW * len(MEL)
        widths = [size, 128, 128, 128, 128, 8, 128, 128, 128, 128]
        layers = []
        for a, b in zip(widths, widths[1:]):
            layers += [nn.Linear(a, b), nn.BatchNorm1d(b), nn.ReLU()]
        self.net = nn.Sequential(*layers, nn.Linear(widths[-1], size)).to(self.device)
        optimiser = torch.optim.Adam(self.net.parameters(), lr=1e-3)

        clips = torch.as_tensor(np.asarray(normal), device=self.device)
        starts = clips.shape[1] - WINDOW + 1
        for _ in range(self.epochs):
            order = torch.randperm(len(clips) * starts, device=self.device)
            for chosen in order.split(self.batch):
                x = self._windows(clips, chosen // starts, chosen % starts)
                loss = ((self.net(x) - x) ** 2).mean()
                optimiser.zero_grad()
                loss.backward()
                optimiser.step()
        self.net.eval()
        return self

    @torch.no_grad()
    def score(self, clips):
        scores = []
        for clip in clips:
            clip = torch.as_tensor(np.asarray(clip), device=self.device)[None]
            frame = torch.arange(clip.shape[1] - WINDOW + 1, device=self.device)
            x = self._windows(clip, torch.zeros_like(frame), frame)
            scores.append(((self.net(x) - x) ** 2).mean().item())
        return np.array(scores)


class Beats:
    """Microsoft's BEATs, trained on two million YouTube clips, used here without more training.

    `layers` is how many of its 12 layers to run. It returns the output of the last of them,
    as (clips, moments, 8 tone ranges, 768 numbers).
    """

    def __init__(self, layers=LAYERS, device=None):
        sys.path.insert(0, str(BEATS_DIR / "code"))
        from BEATs import BEATs, BEATsConfig

        # weights_only: a model file can hide code, and this refuses to run any
        saved = torch.load(BEATS_DIR / "model.pt", map_location="cpu", weights_only=True)
        net = BEATs(BEATsConfig(saved["cfg"]))
        net.load_state_dict(saved["model"])
        net.predictor = None  # it names everyday sounds, which we don't need
        net.encoder.layers = net.encoder.layers[:layers]
        self.device = device or best_device()
        self.net = net.eval().to(self.device)

    @torch.inference_mode()
    def __call__(self, audio):
        """`audio` is (clips, samples) at 16 kHz."""
        audio = torch.as_tensor(np.asarray(audio), device=self.device)
        if audio.shape[1] < RATE:
            raise ValueError("BEATs needs at least one second of sound")
        # Full precision: half precision turns every number into NaN, and isn't faster here
        return self.net.extract_features(audio)[0].unflatten(1, (-1, 8))


def summarise(moments, machine_type):
    """One BEATs clip (moments, 8, 768) to 6144 numbers. Chosen on the tune clips.

    Steady machines keep the average, and bursty ones keep how much each number varies.
    """
    kept = moments.std(0) if machine_type in BURSTY else moments.mean(0)
    return kept.flatten().cpu().numpy()


def beats_fingerprints(paths):
    beats = Beats()
    for path in paths:
        yield summarise(beats(load_clip(DATA_DIR / path)[None])[0], describe(path)["type"])
