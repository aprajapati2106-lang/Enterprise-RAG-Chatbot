import time

import pinecone

import vector_store

print("pinecone version:", pinecone.__version__)

vector_store.upsert_chunks(999, 1, "demo.txt", [{"text": "Notice period is 60 days.", "parent_id": 1}])
print("1. Upsert OK, 15 second rah jovo...")
time.sleep(15)

hits = vector_store.search(999, "What is the notice period?", top_k=2)
print("2. Search result:", [h["text"] for h in hits])

vector_store.delete_document(999, 1)
print("3. Delete OK")
