"""Hardware-friendly 384-dim embedder with pluggable SentenceTransformer adapter."""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

_TOKEN_RE = re.compile(r"[a-z0-9]+")


class TextEmbedder(Protocol):
    """Project-owned embedder interface."""

    model_name: str
    model_version: str
    dimensions: int

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Encode texts into fixed-dimension L2-normalized vectors."""


class HashingBiomedicalEmbedder:
    """Lightweight CPU-only 384-dim feature-hashing embedder (zero weight download)."""

    model_name = "pharmaguard-hash-384"
    model_version = "0.1.0"
    dimensions = 384

    def embed_one(self, text: str) -> list[float]:
        """Compute L2-normalized 384-dim unigram+bigram feature hash vector."""
        vec = [0.0] * self.dimensions
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec

        features = list(tokens) + [f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)]
        for feat in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % self.dimensions
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        return vec

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of texts."""
        return [self.embed_one(t) for t in texts]
