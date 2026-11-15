# Retrieval variants

`retrieve_documents(query, index, variant=..., k=..., ...)` and
`build_retriever(RetrievalConfig(...))` provide deterministic retrieval for list- or dictionary-
based document collections. The supported variants are:

| Variant | Method |
| --- | --- |
| `v0_naive` | Token-frequency cosine overlap baseline |
| `bm25` | BM25 term-frequency ranking |
| `tfidf` | TF-IDF cosine ranking |
| `field_boost` | Token overlap with configurable title, tag, and summary weights |
| `hybrid` | Weighted cosine, normalized BM25, and field relevance |

Use the same query, document index, and configuration to reproduce a ranking. Results are ordered
by descending score and then document ID for stable ties. `k=0` returns no results; unknown
variants and invalid configuration raise `ValueError`.

These are lexical methods. They do not generate embeddings, understand paraphrases, or prove that
a portfolio item entails a proposal claim. Record retrieval and claim-verification evaluation
separately before drawing conclusions about quality.
