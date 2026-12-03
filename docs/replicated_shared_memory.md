# Replicated Shared Memory for Distributed Log Anomaly Detection

## 1. Project Overview

**Course:** COMP 6231 – Distributed System Design  
**University:** Concordia University

**Project:** Distributed Multi-Agent System for Real-Time Log Anomaly Detection and Incident Analysis

This module implements a replicated shared memory system using Qdrant to store, retrieve, and compare previously analyzed incidents. Its objective is to reduce redundant LLM calls by identifying similar incidents and retrieving relevant previous analyses.

## 2. Main Features

- Three-node distributed Qdrant cluster.
- Data replication across three nodes.
- Automatic client-side failover.
- Incident storage and similarity-based retrieval.
- Log normalization.
- IDF-weighted vector embeddings.
- Hybrid similarity using cosine similarity and weighted Jaccard similarity.
- Embedding configuration consistency.
- Anomaly detection evaluation.
- LLM call savings evaluation.

## 3. Project Structure

| File or directory | Purpose |
|---|---|
| memory/embeddings.py | Text embedding generation |
| memory/event_signatures.py | Event signatures and Jaccard similarity |
| memory/hdfs_parser.py | HDFS log parsing |
| memory/hdfs_shared_memory.py | HDFS incident storage and retrieval |
| memory/log_normalizer.py | Log normalization |
| memory/prepare_embedding_config.py | Embedding configuration generation |
| memory/shared_memory.py | Qdrant communication and automatic failover |
| memory/weighted_block_embeddings.py | IDF-weighted embeddings |
| scoring/evaluation.py | Anomaly detection and LLM savings evaluation |
| infra/docker-compose.qdrant.yml | Three-node Qdrant cluster configuration |
| requirements.txt | Python dependencies |
| data/ | Dataset and embedding configuration |
| tests/ | Testing and verification scripts |
| docs/replicated_shared_memory.md | Technical documentation |

## 4. System Requirements

- Python 3.11
- Docker
- Docker Compose
- Python dependencies listed in requirements.txt

Install the dependencies:

`python -m pip install -r requirements.txt`

## 5. Starting the Qdrant Cluster

Execute:

`docker compose -f infra/docker-compose.qdrant.yml up -d`

Verify the running containers:

`docker compose -f infra/docker-compose.qdrant.yml ps`

| Node | Local endpoint |
|---|---|
| Node 1 | http://localhost:6333 |
| Node 2 | http://localhost:6343 |
| Node 3 | http://localhost:6353 |

The HDFS incident collection uses:

- Collection name: hdfs_incidents
- Vector dimension: 384
- Replication factor: 3
- Write consistency factor: 2
- Number of shards: 1
- Distance metric: Cosine

## 6. Incident Representation

Each stored incident contains:

- Unique incident identifier
- HDFS block identifier
- Original log messages
- Vector embedding
- Event signature
- Incident analysis
- Severity
- Embedding configuration identifier
- Timestamp

The embedding model is all-MiniLM-L6-v2.

## 7. Hybrid Similarity

Incident retrieval combines two similarity measures:

- Cosine similarity between IDF-weighted vector embeddings.
- Weighted Jaccard similarity between normalized event signatures.

The preliminary similarity thresholds are:

| Metric | Threshold |
|---|---:|
| Cosine similarity | 0.95 |
| Weighted Jaccard similarity | 0.80 |

Both conditions must be satisfied for an incident to be returned as a candidate.

These thresholds are experimental and require further validation. A similarity match does not necessarily establish an identical root cause.

## 8. Integration Functions

The primary functions provided by hdfs_shared_memory.py are:

- create_hdfs_collection()
- save_hdfs_incident()
- find_similar_hdfs_incidents()
- count_hdfs_incidents()

The AI Analyst agent can query shared memory before requesting a new LLM analysis.

If a suitable previous analysis is available and validated for reuse, an unnecessary LLM call may be avoided. Otherwise, the new incident should be analyzed and its results stored in shared memory.

## 9. Dataset

The current prototype uses an HDFS log sample and its corresponding ground-truth labels.

| Statistic | Value |
|---|---:|
| Log entries | 100,000 |
| Unique HDFS blocks | 7,940 |
| Normal blocks | 7,627 |
| Anomalous blocks | 313 |
| Ground-truth label coverage | 100% |
| Normalized event templates | 22 |

Ground-truth labels are used for evaluation rather than incident prediction.

### Dataset Source and Attribution

The HDFS dataset is provided by Loghub:

https://github.com/logpai/loghub

The ground-truth labels (anomaly_label.csv) were obtained
from the Loglizer repository:

https://github.com/logpai/loglizer/tree/master/data/HDFS

The dataset is used for academic and research purposes.

### Reference

Xu, W., Huang, L., Fox, A., Patterson, D., and Jordan, M.
(2009). Detecting Large-Scale System Problems by Mining
Console Logs. ACM Symposium on Operating Systems
Principles (SOSP).

### Downloading the Ground-Truth Labels

The anomaly_label.csv file is not included in this repository.

To download it, execute the following command from the
repository root using PowerShell:

```powershell
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/logpai/loglizer/master/data/HDFS/anomaly_label.csv" -OutFile "data/anomaly_label.csv"
```

For Linux or macOS, execute:

```bash
curl -fL "https://raw.githubusercontent.com/logpai/loglizer/master/data/HDFS/anomaly_label.csv" -o data/anomaly_label.csv
```

The downloaded file should contain 575,061 labeled HDFS blocks.

## 10. Running Tests

Execute the following commands from the repository root:

`python -m tests.test_evaluation`

`python -m tests.test_llm_savings`

`python -m tests.test_hdfs_retrieval`

The first two tests use simulated inputs and do not require Qdrant.

The HDFS retrieval test requires a running three-node Qdrant
cluster.

The test automatically creates a unique temporary collection,
inserts an illustrative incident, verifies hybrid similarity
retrieval, and removes the temporary collection afterward.

No pre-existing incidents are required. The original shared
memory collection is not modified during the test.

All three tests have passed locally after restructuring
the modules into the team's repository.

Actual anomaly detection performance and LLM savings
will be measured after integrating all agents.
## 11. Verified Local Results

The following functionalities have been successfully demonstrated locally:

- Three-node cluster initialization.
- Incident replication across three nodes.
- Incident storage and retrieval.
- Replica consistency checks.
- Leader re-election following node failure.
- Reading and writing during a single-node failure.
- Automatic client failover.
- Node recovery and synchronization.
- Hybrid incident retrieval during a single-node failure.
- Evaluation metric calculations.
- LLM savings metric calculations.

## 12. Evaluation Metrics

The evaluation module supports:

- True positives (caught anomalies)
- False negatives (missed anomalies)
- False positives (false alarms)
- True negatives
- Precision
- Recall
- F1-score
- Accuracy
- Number of LLM calls saved
- Percentage of LLM calls saved

Actual detection performance and LLM savings will be measured after integration with the other agents.

## 13. Current Limitations and Future Work

- Complete integration with the Watcher, AI Analyst, and Reporter agents.
- Deployment across independent cloud machines.
- Validation of similarity thresholds using real incident analyses.
- Evaluation using actual anomaly predictions and LLM usage.
- Secure communication and authentication for cloud deployment.
- Verification of Linux dependency compatibility.
- Pinning the Qdrant image and embedding model revisions.
- Removing or isolating illustrative test incidents before production use.

The current three-node cluster runs in Docker containers on one physical machine. Therefore, local tests demonstrate container-level fault tolerance, not protection against physical host failure.

## 14. Implementation Status

The replicated shared memory prototype has been implemented and locally tested. Final system integration, cloud deployment, and end-to-end performance evaluation remain pending.


### Function Parameters

#### save_hdfs_incident()

| Parameter | Description |
|---|---|
| block_id | HDFS block identifier |
| logs | List of original log messages |
| analysis | Incident analysis generated by the AI Analyst |
| severity | Incident severity |
| incident_id | Optional unique incident identifier; default is None |

Returns the identifier of the stored incident.

#### find_similar_hdfs_incidents()

| Parameter | Description | Default |
|---|---|---|
| logs | List of log messages to analyze | Required |
| cosine_threshold | Minimum cosine similarity | 0.95 |
| jaccard_threshold | Minimum weighted Jaccard similarity | 0.80 |
| limit | Maximum number of returned matches | 5 |
| candidate_limit | Maximum number of initial vector-search candidates | 50 |

Returns a list of similar incident candidates containing previous analyses and similarity scores.

An empty list indicates that no candidate satisfied both similarity thresholds within the searched candidates.

A returned candidate should be validated before reusing its analysis. Similarity alone does not guarantee an identical root cause.

#### count_hdfs_incidents()

Returns the exact number of incidents stored in the collection.

#### create_hdfs_collection()

Creates the replicated HDFS incident collection if it does not already exist.