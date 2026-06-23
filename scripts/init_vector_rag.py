from app.rag.store import rebuild_rag_from_travel_data
from app.rag.vector_store import ensure_collection, is_vector_enabled, recreate_collection


def main(recreate: bool = False) -> None:
    if is_vector_enabled():
        if recreate:
            recreate_collection()
        else:
            ensure_collection()
    stats = rebuild_rag_from_travel_data()
    suffix = " with vector sync" if is_vector_enabled() else ""
    print(f"Vector RAG initialized: {stats['documents']} documents, {stats['chunks']} chunks{suffix}")

if __name__ == "__main__":
    import sys

    main(recreate="--recreate" in sys.argv)
