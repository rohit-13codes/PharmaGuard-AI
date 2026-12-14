"""Lightweight phrase-aware reranker for retrieved passages."""

from __future__ import annotations

from dataclasses import replace

from rag_engine.retrieval.retriever import RetrievedPassage, tokenize_keywords


class LexicalPhraseReranker:
    """Boosts passages containing exact bigram/phrase matches from the user query."""

    def rerank(
        self,
        *,
        query: str,
        passages: list[RetrievedPassage],
        top_k: int = 5,
    ) -> list[RetrievedPassage]:
        """Re-score retrieved passages with bigram/phrase alignment."""
        tokens = tokenize_keywords(query)
        bigrams = [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
        reranked: list[RetrievedPassage] = []

        for p in passages:
            lower_text = p.content_text.lower()
            phrase_hits = sum(1 for bg in bigrams if bg in lower_text)
            bonus = (0.15 * phrase_hits / len(bigrams)) if bigrams else 0.0
            new_score = round(min(1.0, p.combined_score + bonus), 4)
            reranked.append(replace(p, combined_score=new_score))

        reranked.sort(key=lambda item: (item.combined_score, item.keyword_score), reverse=True)
        return reranked[:top_k]
