"""Compare exact-token BM25 with typo-tolerant character-trigram matching."""

import math
import re
from collections import Counter
from itertools import chain
from typing import Literal

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from .dataset import Runbook

Method = Literal["bm25", "trigram"]
STOP = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "by",
        "for",
        "from",
        "how",
        "i",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "the",
        "to",
        "we",
        "with",
    ]
)


def tokens(text: str) -> list[str]:
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP]


def trigrams(word: str) -> set[str]:
    padded = f"^{word}$"
    return {padded[i : i + 3] for i in range(len(padded) - 2)}


def rank_documents(books: tuple[Runbook, ...], query: str, method: Method) -> list[str]:
    terms = set(tokens(query))
    if not books or not terms:
        return []
    counts = [Counter(tokens(f"{doc.title} {doc.text}")) for doc in books]
    # Document frequency counts each term at most once per document.
    frequencies = Counter(chain.from_iterable(count.keys() for count in counts))
    avg_length = sum(count.total() for count in counts) / len(counts) or 1.0
    weights = {
        word: math.log1p((len(books) - df + 0.5) / (df + 0.5)) for word, df in frequencies.items()
    }
    scores = []
    for doc, count in zip(books, counts, strict=True):
        if method == "bm25":
            norm = 1.2 * (0.25 + 0.75 * count.total() / avg_length)
            score = sum(
                weights[word] * count[word] * 2.2 / (count[word] + norm)
                for word in sorted(terms & count.keys())
            )
        else:
            score = 0.0
            for term in sorted(terms):
                query_grams = trigrams(term)
                best = 0.0
                for word in count:
                    word_grams = trigrams(word)
                    overlap = len(query_grams & word_grams) / len(query_grams | word_grams)
                    if overlap >= 0.45:
                        best = max(best, overlap * weights[word])
                score += best
        if score > 0:
            scores.append((doc.id, score))
    return sorted_scores(scores)


def sorted_scores(scores: list[tuple[str, float]]) -> list[str]:
    return [key for key, _ in sorted(scores, key=lambda item: (-item[1], item[0]))]


def fuse(rankings: tuple[list[str], ...]) -> list[str]:
    """Reciprocal rank fusion over complete candidate lists, using a fixed constant of 60."""
    totals: Counter[str] = Counter()
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            totals[doc_id] += 1 / (60 + rank)
    return sorted_scores(list(totals.items()))


class ScopedRetriever(BaseRetriever):
    books: tuple[Runbook, ...]
    method: Method

    def _get_relevant_documents(self, query: str) -> list[Document]:
        index = {doc.id: doc for doc in self.books}
        return [
            Document(
                id=key,
                page_content=index[key].text,
                metadata={"release": index[key].release, "title": index[key].title},
            )
            for key in rank_documents(self.books, query, self.method)
        ]
