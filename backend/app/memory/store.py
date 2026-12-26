from collections import Counter
import math
import re

TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


def _tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def rank_entries_hybrid(
    query: str,
    entries: list[dict],
    text_fields: tuple[str, ...],
    limit: int = 10,
) -> list[dict]:
    """Rank entries using TF-IDF cosine similarity plus exact substring bonus."""
    clean_query = query.strip().lower()
    if not clean_query or not entries:
        return entries[:limit]

    query_tokens = _tokenize(clean_query)
    if not query_tokens:
        return [
            item
            for item in entries
            if any(clean_query in str(item.get(f, "")).lower() for f in text_fields)
        ][:limit]

    docs_tokens: list[list[str]] = []
    doc_freq: Counter[str] = Counter()
    for item in entries:
        combined = " ".join(str(item.get(f, "")) for f in text_fields)
        tokens = _tokenize(combined)
        docs_tokens.append(tokens)
        for token in set(tokens):
            doc_freq[token] += 1

    total_docs = len(entries)
    query_counts = Counter(query_tokens)
    scored: list[tuple[float, dict]] = []

    for item, tokens in zip(entries, docs_tokens):
        combined_lower = " ".join(str(item.get(f, "")) for f in text_fields).lower()
        exact_bonus = 1.5 if clean_query in combined_lower else 0.0

        if not tokens:
            if exact_bonus > 0:
                scored.append((exact_bonus, item))
            continue

        doc_counts = Counter(tokens)
        dot = 0.0
        q_norm_sq = 0.0
        d_norm_sq = 0.0

        for token, q_tf in query_counts.items():
            idf = math.log((1 + total_docs) / (1 + doc_freq.get(token, 0))) + 1.0
            q_w = q_tf * idf
            q_norm_sq += q_w * q_w
            if token in doc_counts:
                d_w = doc_counts[token] * idf
                dot += q_w * d_w

        for token, d_tf in doc_counts.items():
            idf = math.log((1 + total_docs) / (1 + doc_freq.get(token, 0))) + 1.0
            d_w = d_tf * idf
            d_norm_sq += d_w * d_w

        cosine = dot / (math.sqrt(q_norm_sq) * math.sqrt(d_norm_sq)) if q_norm_sq and d_norm_sq else 0.0
        score = cosine + exact_bonus
        if score > 0.05:
            scored.append((score, item))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [item for _, item in scored[:limit]]
