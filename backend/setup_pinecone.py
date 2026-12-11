
from pinecone import Pinecone
from config import PINECONE_API_KEY

# Connect Pinecone
pc = Pinecone(api_key=PINECONE_API_KEY)

# Index names
DENSE_INDEX = "ai-enterprise"
SPARSE_INDEX = "ai-enterprise-sparse"

# Get existing indexes
indexes = pc.list_indexes().names()


# Create Dense Index
if DENSE_INDEX not in indexes:

    pc.create_index_for_model(
        name=DENSE_INDEX,
        cloud="aws",
        region="us-east-1",
        embed={
            "model": "llama-text-embed-v2",
            "field_map": {"text": "chunk_text"}
        }
    )

    print("Dense Index Created!")

else:
    print("Dense Index Already Exists!")


# Create Sparse Index
if SPARSE_INDEX not in indexes:

    pc.create_index_for_model(
        name=SPARSE_INDEX,
        cloud="aws",
        region="us-east-1",
        embed={
            "model": "pinecone-sparse-english-v0",
            "field_map": {"text": "chunk_text"}
        }
    )

    print("Sparse Index Created!")

else:
    print("Sparse Index Already Exists!")
