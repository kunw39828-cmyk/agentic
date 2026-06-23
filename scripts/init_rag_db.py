from app.rag.store import rebuild_rag_from_travel_data


def main() -> None:
    stats = rebuild_rag_from_travel_data()
    print(f"RAG initialized: {stats['documents']} documents, {stats['chunks']} chunks")


if __name__ == "__main__":
    main()
