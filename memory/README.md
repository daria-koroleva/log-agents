# memory

Shared incident store for HDFS blocks. The embedding model is `all-MiniLM-L6-v2` (384 dimensions), loaded once in `embeddings.py`.

`encode` used to hang. PyTorch and the Hugging Face tokenizer each start a thread pool, and those pools deadlock inside the model. The process then sits in `encode` with no timeout, so the agent request never reaches Groq.

`embeddings.py` pins both pools to one thread before the model loads (`OMP_NUM_THREADS`, `MKL_NUM_THREADS`, and `TOKENIZERS_PARALLELISM=false`). `encode` holds one lock. A second call waits 30 seconds and then raises `TimeoutError` instead of lining up behind a stuck call.

Search and save call that `encode`, then talk to Qdrant through `execute_with_failover` in `shared_memory.py`. The nodes are `localhost:6333`, `localhost:6343`, and `localhost:6353`, tried in that order. The agents run those calls on a worker thread with a 60-second wait (`agents/analyst.py`, `agents/reporter.py`).
