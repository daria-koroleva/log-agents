
from sentence_transformers import SentenceTransformer
import numpy as np

# Load the embedding model once
model = SentenceTransformer("all-MiniLM-L6-v2")

# Initial experimental similarity threshold
SIMILARITY_THRESHOLD = 0.80


def generate_embedding(text):
    """Convert text into a 384-dimensional vector."""
    return model.encode(text, normalize_embeddings=True)


def cosine_similarity(u, v):
    """Calculate the cosine similarity of two vectors."""
    return float(
        np.dot(u, v) /
        (np.linalg.norm(u) * np.linalg.norm(v))
    )


def are_similar(text1, text2,
                threshold=SIMILARITY_THRESHOLD):
    """Determine whether two incidents are similar."""

    # Generate embeddings
    u = generate_embedding(text1)
    v = generate_embedding(text2)

    # Calculate similarity
    score = cosine_similarity(u, v)

    # Return the decision and similarity score
    return score >= threshold, score


# Execute this section only when running this file directly
if __name__ == "__main__":

    A = "HDFS block replication failed."
    B = "Unable to replicate an HDFS data block."
    C = "User authentication completed successfully."

    print("A vs B:", are_similar(A, B))
    print("A vs C:", are_similar(A, C))
    print("B vs C:", are_similar(B, C))
