"""Detectors learn from normal clips only. A higher score means a stranger sound."""

from sklearn.neighbors import NearestNeighbors


class NearestNeighbour:
    """Score a clip by its distance to the most similar normal clip."""

    def fit(self, normal):
        self.index = NearestNeighbors(n_neighbors=1).fit(normal)
        return self

    def score(self, clips):
        return self.index.kneighbors(clips)[0][:, 0]
