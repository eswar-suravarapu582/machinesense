"""Detectors learn from normal clips only. A higher score means a stranger sound."""

import numpy as np
from sklearn.neighbors import NearestNeighbors


class NearestNeighbour:
    """Score a clip by its distance to the most similar normal clip.

    Each tone band is divided by how much it normally varies. The distance is then divided
    by how far that normal clip is from its own closest neighbour, so clips that resemble
    a rare but normal sound aren't punished for it.
    """

    def fit(self, normal):
        self.normal = np.asarray(normal)
        self.spread = np.maximum(self.normal.std(axis=0), 1e-6)
        self.index = NearestNeighbors(n_neighbors=1).fit(self.normal / self.spread)
        # Asked about its own clips, the index returns each one's closest other clip
        self.spacing = np.maximum(self.index.kneighbors()[0][:, 0], 1e-6)
        return self

    def closest(self, clips):
        """Return each clip's score and the position of its closest normal clip."""
        distance, match = self.index.kneighbors(np.asarray(clips) / self.spread)
        return distance[:, 0] / self.spacing[match[:, 0]], match[:, 0]

    def score(self, clips):
        return self.closest(clips)[0]
