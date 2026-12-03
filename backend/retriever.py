"""
Stage 2: Multi-Source Parallel Retrieval Engine.

Provides a clean EmbeddingBackend interface supporting:
  - TfidfEmbeddingBackend: fast, offline-safe word+char TF-IDF vectors (default)
  - SentenceTransformerBackend: dense all-MiniLM-L6-v2 embeddings

Pairs vector cosine similarity (via FAISS IndexFlatIP with numpy fallback)
with BM25Okapi lexical/exact-error matching across all 4 sources concurrently
via asyncio, merging candidates with Reciprocal Rank Fusion (RRF).
"""

from __future__ import annotations

import asyncio
import os
import re
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

try:
    import faiss  # type: ignore

    faiss.omp_set_num_threads(1)
    HAS_FAISS = True
except Exception:
    HAS_FAISS = False

from backend.config import get_ranking_config, get_settings
from backend.ingestion import IndexedDocument, KnowledgeRepository
from backend.models import ExtractedSignals, SourceType

TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9_.\-]+")


def tokenize_for_bm25(text: str) -> list[str]:
    """
    Tokenize technical text while preserving error signatures (ERR_SYNC_TIMEOUT_804),
    versions (v4.2), and splitting underscore/hyphenated sub-tokens for recall.
    """
    raw_tokens = TOKEN_PATTERN.findall(text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        clean = tok.strip(".-_")
        if not clean:
            continue
        tokens.append(clean)
        if "_" in clean or "-" in clean:
            for part in re.split(r"[_-]+", clean):
                if len(part) >= 2:
                    tokens.append(part)
    return tokens


class EmbeddingBackend(ABC):
    """Pluggable text embedding backend interface for semantic retrieval."""

    name: str = "base"

    @abstractmethod
    def fit(self, corpus: list[str]) -> None:
        """Fit vocabulary/state if required by the backend."""

    @abstractmethod
    def encode(self, texts: list[str]) -> np.ndarray:
        """Encode texts into L2-normalized float32 embeddings of shape (N, D)."""


class TfidfEmbeddingBackend(EmbeddingBackend):
    """
    Fast, deterministic offline embedding backend combining word n-grams (1,2)
    and character-boundary n-grams (3,5) with L2 normalization.
    """

    name = "tfidf_hybrid"

    def __init__(self) -> None:
        self.word_vec = TfidfVectorizer(
            ngram_range=(1, 2),
            sublinear_tf=True,
            lowercase=True,
            token_pattern=r"(?u)\b[a-zA-Z0-9_.\-]{2,}\b",
            max_features=6000,
        )
        self.char_vec = TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            sublinear_tf=True,
            lowercase=True,
            max_features=6000,
        )
        self._fitted = False

    def fit(self, corpus: list[str]) -> None:
        if corpus:
            self.word_vec.fit(corpus)
            self.char_vec.fit(corpus)
            self._fitted = True

    def encode(self, texts: list[str]) -> np.ndarray:
        if not self._fitted:
            self.fit(texts)
        w = self.word_vec.transform(texts) * 0.72
        c = self.char_vec.transform(texts) * 0.28
        mat = hstack([w, c])
        mat_norm = normalize(mat, norm="l2", axis=1, copy=False)
        return mat_norm.toarray().astype("float32")


class SentenceTransformerBackend(EmbeddingBackend):
    """Dense neural embedding backend powered by SentenceTransformers (all-MiniLM-L6-v2)."""

    def __init__(self, model_name: str) -> None:
        os.environ.setdefault("HF_HUB_OFFLINE", "1")
        os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
        from sentence_transformers import SentenceTransformer

        self.name = f"sentence_transformers:{model_name}"
        self.model = SentenceTransformer(model_name, local_files_only=True)

    def fit(self, corpus: list[str]) -> None:
        return None

    def encode(self, texts: list[str]) -> np.ndarray:
        return self.model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        ).astype("float32")


def create_embedding_backend(corpus: list[str]) -> EmbeddingBackend:
    """Instantiate configured embedding backend with safe TF-IDF fallback."""
    settings = get_settings()
    if settings.embedding_backend == "sentence_transformers":
        try:
            backend: EmbeddingBackend = SentenceTransformerBackend(settings.embedding_model)
            backend.fit(corpus)
            return backend
        except Exception:
            pass
    fallback = TfidfEmbeddingBackend()
    fallback.fit(corpus)
    return fallback


@dataclass
class RetrievedCandidate:
    """Candidate returned from Stage 2 parallel retrieval for a single source."""

    doc: IndexedDocument
    semantic_score: float
    lexical_score: float
    rrf_score: float
    matched_terms: list[str]


class SourceIndex:
    """Combined vector cosine index (FAISS or numpy) + BM25 lexical index for one source."""

    def __init__(
        self,
        source_type: SourceType,
        docs: list[IndexedDocument],
        embedder: EmbeddingBackend,
    ) -> None:
        self.source_type = source_type
        self.docs = docs
        self.embedder = embedder

        texts = [doc.semantic_text for doc in docs]
        self.embeddings = embedder.encode(texts)

        if HAS_FAISS and len(docs) > 0:
            dim = self.embeddings.shape[1]
            self.faiss_index = faiss.IndexFlatIP(dim)
            self.faiss_index.add(self.embeddings)
        else:
            self.faiss_index = None

        self.tokenized_corpus = [tokenize_for_bm25(doc.lexical_text) for doc in docs]
        self.bm25 = BM25Okapi(self.tokenized_corpus)
        self.doc_token_sets = [set(toks) for toks in self.tokenized_corpus]

    def _vector_search(self, q_vec: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        # Use lock-free numpy cosine dot-product for fast, thread-safe async fan-out
        # on small/medium corpora; use FAISS IndexFlatIP for larger scales (>500 docs).
        if self.faiss_index is not None and len(self.docs) > 500:
            scores, indices = self.faiss_index.search(q_vec, len(self.docs))
            return scores[0], indices[0]
        sims = (self.embeddings @ q_vec[0]).astype("float32")
        order = np.argsort(-sims)
        return sims[order], order

    def search(
        self,
        q_vec: np.ndarray,
        lexical_query: str,
        error_signatures: list[str],
        top_k: int,
        rrf_k: int,
    ) -> list[RetrievedCandidate]:
        """Run dense/vector cosine search + BM25 search and fuse via RRF."""
        if not self.docs:
            return []

        k = min(top_k, len(self.docs))

        # 1. Vector cosine similarity search
        sim_scores, sim_indices = self._vector_search(q_vec)

        semantic_by_idx: dict[int, float] = {}
        semantic_rank: dict[int, int] = {}
        is_tfidf = isinstance(self.embedder, TfidfEmbeddingBackend)
        for rank, (idx, raw_sim) in enumerate(zip(sim_indices, sim_scores), start=1):
            if idx < 0:
                continue
            # Calibrate sparse TF-IDF cosine (~0.08-0.55) onto comparable [0, 1] scale
            # without inflating near-zero novel queries (< 0.08 stays low).
            sim_val = float(max(0.0, raw_sim))
            if is_tfidf:
                calibrated = min(1.0, sim_val / (sim_val + 0.22)) if sim_val > 0 else 0.0
            else:
                calibrated = min(1.0, sim_val)
            semantic_by_idx[int(idx)] = calibrated
            if rank <= k and calibrated > 0.12:
                semantic_rank[int(idx)] = rank

        # 2. BM25 lexical search
        q_tokens = tokenize_for_bm25(lexical_query)
        raw_bm25 = self.bm25.get_scores(q_tokens) if q_tokens else np.zeros(len(self.docs))

        bm25_order = np.argsort(-raw_bm25)
        lexical_rank: dict[int, int] = {}
        for rank, idx in enumerate(bm25_order[:k], start=1):
            if raw_bm25[idx] > 0.5:
                lexical_rank[int(idx)] = rank

        candidate_indices = set(semantic_rank.keys()) | set(lexical_rank.keys())

        q_token_set = {t for t in q_tokens if len(t) >= 3}
        sig_lower = [s.lower() for s in error_signatures if s]

        candidates: list[RetrievedCandidate] = []
        for idx in candidate_indices:
            doc = self.docs[idx]
            sem_score = semantic_by_idx.get(idx, 0.0)

            bm25_val = float(max(0.0, raw_bm25[idx]))
            lex_score = min(1.0, bm25_val / (bm25_val + 11.0)) if bm25_val > 0 else 0.0

            doc_lex_lower = doc.lexical_text.lower()
            exact_sig_hits = [s for s in sig_lower if s in doc_lex_lower]
            if exact_sig_hits:
                lex_score = min(1.0, max(lex_score, 0.80) + 0.10 * len(exact_sig_hits))

            matched_tokens = sorted(q_token_set & self.doc_token_sets[idx])
            matched_terms = list(dict.fromkeys([*exact_sig_hits, *matched_tokens[:8]]))

            r_sem = semantic_rank.get(idx)
            r_lex = lexical_rank.get(idx)
            rrf = (1.0 / (rrf_k + r_sem) if r_sem else 0.0) + (
                1.0 / (rrf_k + r_lex) if r_lex else 0.0
            )

            candidates.append(
                RetrievedCandidate(
                    doc=doc,
                    semantic_score=round(sem_score, 4),
                    lexical_score=round(lex_score, 4),
                    rrf_score=round(rrf, 6),
                    matched_terms=matched_terms,
                )
            )

        candidates.sort(key=lambda c: (c.rrf_score, c.semantic_score + c.lexical_score), reverse=True)
        return candidates[:top_k]


class MultiSourceRetriever:
    """Coordinates parallel FAISS/numpy + BM25 retrieval across all 4 support repositories."""

    def __init__(self, repository: KnowledgeRepository) -> None:
        self.repository = repository
        all_texts = [
            doc.semantic_text
            for docs in repository.docs_by_source.values()
            for doc in docs
        ]
        self.embedder = create_embedding_backend(all_texts)
        self.indexes: dict[SourceType, SourceIndex] = {
            source_type: SourceIndex(source_type, docs, self.embedder)
            for source_type, docs in repository.docs_by_source.items()
        }

    def _build_queries(
        self, raw_ticket: str, signals: ExtractedSignals, expanded_terms: str = ""
    ) -> tuple[str, str]:
        """Construct semantic query and exact lexical query from ticket + signals + expansions."""
        symptom_str = " ".join(signals.symptoms)
        err_str = " ".join(signals.error_signatures)
        changes_str = " ".join(signals.recent_changes)
        semantic_query = (
            f"{signals.normalized_technical_query}. {expanded_terms}. "
            f"Component: {signals.component}. Version: {signals.product_version}. "
            f"Symptoms: {symptom_str}. Errors: {err_str}. {raw_ticket}"
        ).strip()
        lexical_query = " ".join(
            part
            for part in [
                signals.component,
                signals.product_version,
                err_str,
                symptom_str,
                changes_str,
                expanded_terms,
                raw_ticket,
            ]
            if part
        )
        return semantic_query, lexical_query

    async def retrieve_all(
        self,
        raw_ticket: str,
        signals: ExtractedSignals,
        expanded_terms: str = "",
    ) -> tuple[dict[SourceType, list[RetrievedCandidate]], int]:
        """Search all four sources concurrently using asyncio.gather."""
        cfg = get_ranking_config()
        top_k = int(cfg.get("top_k_per_source", 12))
        rrf_k = int(cfg.get("rrf_k", 60))
        semantic_query, lexical_query = self._build_queries(raw_ticket, signals, expanded_terms)
        q_vec = self.embedder.encode([semantic_query])

        async def _search_source(source_type: SourceType) -> tuple[SourceType, list[RetrievedCandidate]]:
            idx = self.indexes[source_type]
            res = idx.search(
                q_vec,
                lexical_query,
                signals.error_signatures,
                top_k,
                rrf_k,
            )
            return source_type, res

        pairs = await asyncio.gather(
            _search_source("open_cases"),
            _search_source("bugs"),
            _search_source("playbooks"),
            _search_source("resolved_cases"),
        )
        results = dict(pairs)
        total_scanned = sum(len(docs) for docs in self.repository.docs_by_source.values())
        return results, total_scanned

    def retrieve_all_sync(
        self,
        raw_ticket: str,
        signals: ExtractedSignals,
        expanded_terms: str = "",
    ) -> tuple[dict[SourceType, list[RetrievedCandidate]], int]:
        """Parallel ThreadPoolExecutor variant for synchronous CLI/eval execution."""
        cfg = get_ranking_config()
        top_k = int(cfg.get("top_k_per_source", 12))
        rrf_k = int(cfg.get("rrf_k", 60))
        semantic_query, lexical_query = self._build_queries(raw_ticket, signals, expanded_terms)
        q_vec = self.embedder.encode([semantic_query])

        sources: list[SourceType] = ["open_cases", "bugs", "playbooks", "resolved_cases"]
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = {
                src: pool.submit(
                    self.indexes[src].search,
                    q_vec,
                    lexical_query,
                    signals.error_signatures,
                    top_k,
                    rrf_k,
                )
                for src in sources
            }
            results = {src: fut.result() for src, fut in futures.items()}

        total_scanned = sum(len(docs) for docs in self.repository.docs_by_source.values())
        return results, total_scanned
