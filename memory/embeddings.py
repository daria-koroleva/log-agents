import os

# Set before torch and the tokenizer load. One thread, no tokenizer pool.
# Two OpenMP pools, or a tokenizer thread plus the agent thread, deadlocks encode.
os.environ["TOKENIZERS_PARALLELISM"] = "false"
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"

import threading

import numpy as np
import torch

torch.set_num_threads(1)

from sentence_transformers import SentenceTransformer

# Load the embedding model once
model = SentenceTransformer("all-MiniLM-L6-v2")

# Initial experimental similarity threshold
SIMILARITY_THRESHOLD = 0.80

# encode is a native call. A second call waits, then fails, instead of piling up behind a stuck one.
_encode_lock = threading.Lock()
_encode = model.encode
_ENCODE_WAIT = 30


def encode(sentences, **kwargs):
    """Embed text. One call at a time, and a busy model raises instead of hanging the caller."""
    if not _encode_lock.acquire(timeout=_ENCODE_WAIT):
        raise TimeoutError("embedding model is busy")
    try:
        kwargs.setdefault("show_progress_bar", False)
        return _encode(sentences, **kwargs)
    finally:
        _encode_lock.release()


model.encode = encode


def generate_embedding(text):
    """Convert text into a 384-dimensional vector."""
    return encode(text, normalize_embeddings=True)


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
