"""
Quick verification that ChromaDB is installed and working correctly.
Run this once, confirm output, then delete or keep as a sanity check.
"""

import chromadb
from chromadb.utils import embedding_functions

# Persistent client -> writes to a local folder, survives restarts
client = chromadb.PersistentClient(path="./chroma_data")

# Use sentence-transformers embedding model (matches locked stack: all-MiniLM-L6-v2)
embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name="all-MiniLM-L6-v2"
)

collection = client.get_or_create_collection(
    name="iris_test",
    embedding_function=embedding_fn
)

collection.add(
    documents=["Pump seal failure due to cavitation in high suction lift conditions"],
    ids=["test_doc_1"]
)

results = collection.query(
    query_texts=["cavitation causing seal damage"],
    n_results=1
)

print("ChromaDB test result:")
print(results["documents"])
print("\nIf you see the pump seal failure text above, ChromaDB is working correctly.")
