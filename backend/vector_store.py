from pinecone import Pinecone

from config import PINECONE_API_KEY

DENSE_INDEX = "ai-enterprise"
SPARSE_INDEX = "ai-enterprise-sparse"

_pc = Pinecone(api_key=PINECONE_API_KEY)
_indexes = {}


def _index(name: str):
    if name not in _indexes:
        _indexes[name] = _pc.Index(name=name)
    return _indexes[name]


def _namespace(user_id: int) -> str:
    
    return f"user-{user_id}"


def upsert_chunks(user_id: int, document_id: int, filename: str, children: list[dict]) -> None:
    """children = [{"text": "...", "parent_id": 12}, ...]"""
    ns = _namespace(user_id)
    records = [
        {
            "_id": f"{document_id}#{i}",
            "chunk_text": child["text"],
            "parent_id": child["parent_id"],
            "document_id": document_id,
            "filename": filename,
        }
        for i, child in enumerate(children)
    ]
    for start in range(0, len(records), 90):
        batch = records[start:start + 90]
        _index(DENSE_INDEX).upsert_records(namespace=ns, records=batch)
        _index(SPARSE_INDEX).upsert_records(namespace=ns, records=batch)


def _search_one(index_name: str, user_id: int, query: str, top_k: int, document_id: int | None):
    params = {
        "namespace": _namespace(user_id),
        "top_k": top_k,
        "inputs": {"text": query},
        "fields": ["chunk_text", "parent_id", "document_id", "filename"],
    }
    if document_id:
        params["filter"] = {"document_id": {"$eq": document_id}}
    return _index(index_name).search(**params).result.hits


def search(user_id: int, query: str, top_k: int = 10, document_id: int | None = None) -> list[dict]:
    """Dense + sparse banne ma shodhi ne bhegu kare (hybrid search)."""
    scores: dict[str, float] = {}
    found: dict[str, dict] = {}
    failures = 0

    for index_name in (DENSE_INDEX, SPARSE_INDEX):
        try:
            hits = _search_one(index_name, user_id, query, top_k * 2, document_id)
        except Exception as e:
            print(f"{index_name} search failed:", e)
            failures += 1
            continue
        for rank, hit in enumerate(hits):
            hit_id = getattr(hit, "id", None) or hit["_id"]
            scores[hit_id] = scores.get(hit_id, 0) + 1 / (60 + rank)
            fields = hit.fields
            parent_id = fields.get("parent_id")
            found[hit_id] = {
                "id": hit_id,
                "text": fields.get("chunk_text", ""),
                "parent_id": int(parent_id) if parent_id is not None else None,
                "document_id": fields.get("document_id"),
                "filename": fields.get("filename", ""),
            }

    if failures == 2:
        raise RuntimeError("Both Pinecone searches failed")

    best = sorted(scores, key=scores.get, reverse=True)[:top_k]
    return [found[i] for i in best]


def delete_document(user_id: int, document_id: int) -> None:
    ns = _namespace(user_id)
    for index_name in (DENSE_INDEX, SPARSE_INDEX):
        index = _index(index_name)
        for page in index.list(prefix=f"{document_id}#", namespace=ns):
            # SDK version pramane page ma ids ke objects hoy
            items = getattr(page, "vectors", page)
            ids = [getattr(item, "id", item) for item in items]
            if ids:
                index.delete(ids=ids, namespace=ns)
