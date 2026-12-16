import hashlib
import re
import zlib
from typing import List
import numpy as np

from app.core.config import settings
from app.core.logging import logger

WORD_RE = re.compile(r"[a-zA-Z0-9₹$€£%]+")


class EmbeddingService:
    """
    Configurable dense embedding generator with disk caching by content hash.
    Uses pure-NumPy Hashing + Johnson-Lindenstrauss Random Projection over word n-grams
    and character trigrams for fast, zero-external-dependency semantic vectors,
    and supports Gemini / OpenAI embedding APIs.
    """

    def __init__(self, dim: int = 256):
        self.dim = dim
        self._word_buckets = 4096
        self._char_buckets = 2048
        rng = np.random.RandomState(42)
        self._proj_word = rng.normal(0, 1.0 / np.sqrt(dim), size=(self._word_buckets, dim)).astype(np.float32)
        self._proj_char = rng.normal(0, 1.0 / np.sqrt(dim), size=(self._char_buckets, dim)).astype(np.float32)

        self.cache_dir = settings.processed_path / "embedding_cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _cache_key(self, text: str, provider: str) -> str:
        return hashlib.sha256(f"{provider}:{self.dim}:{text}".encode("utf-8")).hexdigest()

    def _normalize(self, mat: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(mat, axis=1, keepdims=True)
        norms = np.where(norms == 0, 1.0, norms)
        return (mat / norms).astype(np.float32)

    def _embed_local_batch(self, texts: List[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        w_mat = np.zeros((len(texts), self._word_buckets), dtype=np.float32)
        c_mat = np.zeros((len(texts), self._char_buckets), dtype=np.float32)

        for row_idx, text in enumerate(texts):
            tokens = [t.lower() for t in WORD_RE.findall(text or "") if len(t) > 1]
            # Unigrams & bigrams
            for i, tok in enumerate(tokens):
                b = zlib.crc32(tok.encode("utf-8")) % self._word_buckets
                w_mat[row_idx, b] += 1.0
                if i + 1 < len(tokens):
                    bg = f"{tok}_{tokens[i + 1]}"
                    b2 = zlib.crc32(bg.encode("utf-8")) % self._word_buckets
                    w_mat[row_idx, b2] += 1.0

            # Character 3-4 grams for morphological/OCR tolerance
            clean = " ".join(tokens)[:1800]
            for n in (3, 4):
                for j in range(max(0, len(clean) - n + 1)):
                    gram = clean[j:j + n]
                    cb = zlib.crc32(gram.encode("utf-8")) % self._char_buckets
                    c_mat[row_idx, cb] += 1.0

        w_dense = w_mat @ self._proj_word
        c_dense = c_mat @ self._proj_char
        w_dense = self._normalize(w_dense)
        c_dense = self._normalize(c_dense)
        return self._normalize(0.72 * w_dense + 0.28 * c_dense)

    def embed_texts(self, texts: List[str], use_cache: bool = True) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)

        provider = settings.EMBEDDING_PROVIDER.lower()
        results: List[np.ndarray | None] = [None] * len(texts)
        missing_indices: List[int] = []
        missing_texts: List[str] = []

        if use_cache:
            for i, txt in enumerate(texts):
                ck = self._cache_key(txt, provider)
                cache_file = self.cache_dir / f"{ck}.npy"
                if cache_file.exists():
                    try:
                        vec = np.load(cache_file)
                        if vec.shape == (self.dim,):
                            results[i] = vec
                            continue
                    except Exception:
                        pass
                missing_indices.append(i)
                missing_texts.append(txt)
        else:
            missing_indices = list(range(len(texts)))
            missing_texts = texts

        if missing_texts:
            computed = self._compute_provider_embeddings(missing_texts, provider)
            for idx, vec in zip(missing_indices, computed):
                results[idx] = vec
                if use_cache:
                    ck = self._cache_key(texts[idx], provider)
                    try:
                        np.save(self.cache_dir / f"{ck}.npy", vec)
                    except Exception:
                        pass

        return np.vstack([r if r is not None else np.zeros(self.dim, dtype=np.float32) for r in results]).astype(np.float32)

    def _compute_provider_embeddings(self, texts: List[str], provider: str) -> np.ndarray:
        if provider == "gemini" and settings.GEMINI_API_KEY:
            try:
                from google import genai
                client = genai.Client(api_key=settings.GEMINI_API_KEY)
                vecs = []
                for i in range(0, len(texts), 50):
                    batch = [t[:6000] for t in texts[i:i + 50]]
                    resp = client.models.embed_content(model="text-embedding-004", contents=batch)
                    for emb in resp.embeddings:
                        vecs.append(np.array(emb.values[:self.dim], dtype=np.float32))
                arr = np.vstack(vecs)
                return self._normalize(arr)
            except Exception as exc:
                logger.warning("Gemini embeddings failed, falling back to local-svd: %s", exc)

        if provider == "openai" and settings.OPENAI_API_KEY:
            try:
                from openai import OpenAI
                client = OpenAI(api_key=settings.OPENAI_API_KEY)
                vecs = []
                for i in range(0, len(texts), 50):
                    batch = [t[:6000] for t in texts[i:i + 50]]
                    resp = client.embeddings.create(model="text-embedding-3-small", input=batch)
                    for d in resp.data:
                        vecs.append(np.array(d.embedding[:self.dim], dtype=np.float32))
                arr = np.vstack(vecs)
                return self._normalize(arr)
            except Exception as exc:
                logger.warning("OpenAI embeddings failed, falling back to local-svd: %s", exc)

        return self._embed_local_batch(texts)


embedding_service = EmbeddingService(dim=settings.EMBEDDING_DIM)
