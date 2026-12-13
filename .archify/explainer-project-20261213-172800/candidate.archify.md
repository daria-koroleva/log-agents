# How a log line moves through the whole project {#project}

A log line goes into Kafka, a watcher flags it, and the Analyst answers before the Reporter saves it. On the reported HDFS sample, keyword rules caught **90** of **313** labelled problems. This page is the whole repo, including that agent step.

- The loader writes `hdfs-logs` and uses the block id as the Kafka key.
- Watchers in group `watchers` flag nine keywords and POST batches to port `8001`.
- The Analyst replies at once. The Reporter on `8002` appends `reports.jsonl` and tries Qdrant.
- `score.py` compares flagged block ids with `anomaly_label.csv`.

@answer scope="Team 2 · HDFS sample · Kafka · watchers · A2A · Groq"
@meta locale=en quality_profile=showcase
@source readme title="Team folders" path=README.md lines=9:24
@source loader title="Loader file list" path=loader/loader.py lines=34:39
@source parse title="Block id from a line" path=loader/parse.py lines=1:6
@source kafka title="Topic create commands" path=kafka/README.md lines=25:36
@source worker title="Watcher batch constants" path=watcher/worker.py lines=12:21
@source rules title="Keyword rules and grouping" path=watcher/rules.py lines=8:35
@source score title="Score script" path=watcher/score.py lines=9:11
@source watchnote title="Watcher score notes" path=watcher/README.md lines=61:65
@source agentsnote title="Agents run notes" path=agents/README.md lines=7:41
@source incident title="Qdrant save and search hooks" path=agents/incident.py lines=94:136
@source report title="Agents flow report" path=agents/DETAILED_REPORT.md lines=152:171

## Where does each part sit? {#map}

Daria owns Kafka and the loader. Samuel owns the watchers. Aryan owns the two agents. Ahad owns memory and the score against labels.[](source:readme)

@architecture id=system title="From the sample to a scored block"
| sample | HDFS sample | database |
| loader | Loader | backend |
| kafka | Kafka | messagebus |
| watchers | Watchers | frontend |
| analyst | Analyst | backend |
| groq | Groq | cloud |
| reporter | Reporter | backend |
| qdrant | Qdrant | database |
| reports | reports.jsonl | database |
| score | score.py | external |
| sample > loader | read |
| loader > kafka | hdfs-logs | emphasis |
| kafka > watchers | consume |
| watchers > analyst | A2A | emphasis |
| analyst > groq | ask |
| analyst > watchers | reply | dashed |
| analyst > reporter | background | dashed |
| analyst > qdrant | search | dashed |
| reporter > groq | ask |
| reporter > reports | append | emphasis |
| reporter > qdrant | save |
| watchers > score | flagged ids | dashed |

@steps id=map-steps
| step-sample | HDFS sample | `data/hdfs_sample.log`. The parse check read 100,000 lines, and every line had a block id. | system | sample |
| step-loader | Loader | Sends that file to `hdfs-logs`. A missing OpenStack or Zookeeper file is skipped. | system | loader |
| step-kafka | Kafka | Three brokers on `localhost:29092`, `39092`, and `49092`. | system | kafka |
| step-watchers | Watchers | One consumer group, `watchers`. Several workers can share the partitions. | system | watchers |
| step-analyst | Analyst | Port `8001`. Rates each block, then returns severity and a short cause. | system | analyst |
| step-groq | Groq | Model `qwen/qwen3.8-27b` for both agents. | system | groq |
| step-reporter | Reporter | Port `8002`. Runs in the background with `asyncio.create_task`. | system | reporter |
| step-qdrant | Qdrant | Search before the model call, save after the file, for HDFS rows only. | system | qdrant |
| step-reports | reports.jsonl | One row per `block_id`, written even if Qdrant fails. | system | reports |
| step-score | score.py | Offline. Compares flagged ids with the HDFS label file. | system | score |

## How does one HDFS line move? {#line}

The loader keys the Kafka record with the block id. The watcher does not call the Reporter. The Analyst does, after the reply.[](source:loader)

@sequence id=line-path title="One HDFS line, from file to saved report"
| actor loader | Loader | backend |
| actor kafka | Kafka | messagebus |
| actor watcher | Watcher | frontend |
| actor analyst | Analyst | backend |
| actor reporter | Reporter | backend |
| actor qdrant | Qdrant | database |
| phase | Into Kafka |
| loader | kafka | Produce line, key is block id | emphasis |
| kafka | watcher | Poll in group watchers |
| phase | Flag, then the reply |
| watcher | analyst | A2A POST flagged batch | emphasis |
| analyst | qdrant | Search similar HDFS rows | dashed |
| qdrant | analyst | Past incidents, or none | return |
| analyst | watcher | Severity and cause | return |
| phase | Background save |
| analyst | reporter | A2A POST incidents | dashed |
| reporter | qdrant | save_hdfs_incident |

@steps id=line-steps
| line-load | Loader | `extract_block_id` takes the first `blk_` word and strips `.,:;`. | line-path | loader |
| line-kafka | Kafka | Topic `hdfs-logs`. OpenStack and Zookeeper use the other two topics and no key. | line-path | kafka |
| line-watch | Watcher | A keyword hit groups the line by block id, instance id, or `topic:pN`. | line-path | watcher |
| line-analyst | Analyst | One Groq call for the batch. The watcher waits only for this reply. | line-path | analyst |
| line-qdrant | Qdrant | `find_similar_hdfs_incidents`, then later `save_hdfs_incident`. | line-path | qdrant |
| line-reporter | Reporter | Asks Groq for a Description, appends the row, then tries the save. | line-path | reporter |

## What order do you start it? {#run}

Kafka and the three topics come first. The loader can run once the topics exist. Start the Reporter, then the Analyst, then a watcher with `--analyst`.[](source:kafka)

@workflow id=run-order title="Start order for an HDFS run"
| lane up | Start Kafka |
| lane run | Load and judge |
| lane after | Score |
| brokers | Start brokers | messagebus | up |
| topics | Create topics | backend | up |
| load | Load sample | backend | run |
| agents | Start agents | backend | run |
| watch | Run watchers | frontend | run |
| grade | Score flags | external | after |
| brokers > topics | |
| topics > load | |
| load > agents | |
| agents > watch | |
| watch > grade | offline |

@steps id=run-steps
| run-brokers | Start brokers | From `kafka/`, `docker compose up -d`. Image `apache/kafka:4.4.0`. | run-order | brokers |
| run-topics | Create topics | `hdfs-logs`, `openstack-logs`, and `zookeeper-logs`. Six partitions, replication factor 1. | run-order | topics |
| run-load | Load sample | From `loader/`, `python loader.py`. Running it again sends the lines again. | run-order | load |
| run-agents | Start agents | Reporter on `8002`, then Analyst on `8001`. Qdrant is a separate compose file. | run-order | agents |
| run-watch | Run watchers | `python worker.py w1 --analyst http://localhost:8001`. Dry run omits `--analyst`. | run-order | watch |
| run-grade | Score flags | `python score.py` needs the log and `anomaly_label.csv`. That csv is not in the repo. | run-order | grade |

## What did the rules catch? {#rules}

A line is flagged when it contains one of nine words, ignoring case: `exception`, `error`, `fatal`, `fail`, `timeout`, `refused`, `warn`, `empty packet`, `deleting block`.[](source:rules)

The watcher keeps at most 20 lines per block. It sends when 15 blocks are waiting, or after 30 seconds. It allows 10 Analyst calls a minute, and drops a block after 3 tries. Those four numbers are constants in `worker.py`.[](source:worker)

```mermaid title="Labelled HDFS problems the rules caught, as written in the watcher notes"
pie showData
    title Caught vs missed of 313
    "Caught" : 90
    "Missed" : 223
```

| Date in the notes | Caught | False alarms |
| --- | --- | --- |
| Nov 30 | 63 of 313 | 0 |
| Dec 1 | 90 of 313 {good:Two rules added} | 2 |

Dec 1 also says 97.8% of flags were real. Most missed blocks have no bad line. The problem is a missing step, so a keyword rule cannot see it.[](source:watchnote)

`python test_parse.py` was run from `loader/` on 13 Dec 2026. It printed `Lines checked: 100000` and `Lines without a block ID: 0`.

## What do the agents add? {#agents}

The watcher contract stays the same. The Analyst adds severity and a cause of at most 12 words. The Reporter adds a Description and one saved row per `block_id`, which is what Ahad scores on.[](source:agentsnote)

Three batch settings exist, and the watcher code does not read `.env` for them.

| Where it is written | Blocks per batch | Calls per minute |
| --- | --- | --- |
| `watcher/worker.py` | 15 {caution:What the code sends} | 10 |
| `.env.example` | 4 | 1 |
| Agents HDFS report | 2 {good:Used on that run} | 1 |

The example env file says the watcher reads `BATCH_SIZE`. `worker.py` uses its own constants instead. A batch of 3 or 4 blocks often cuts the Analyst JSON, and every block in that batch becomes `Not assessed.`

| Agents HDFS outcome | Count |
| --- | --- |
| Assessed | 69 |
| `Not assessed.` | 8 |

```text title="Agent unit tests, run from agents/ on 13 Dec 2026"
reply checks passed
incident checks passed
```

`test_reply.py` covers JSON shaping with no model call. `test_incident.py` covers the record shape with Qdrant mocked. The full agents writeup is `agents/DETAILED_REPORT.md`. That file was left as it is.[](source:report)

## What is missing from this tree? {#gaps}

The agents call `memory.hdfs_shared_memory` for search and save. This tree has `memory/embeddings.py` and the memory notes, and it does not contain `hdfs_shared_memory.py`. A failed search returns no similar incidents. A failed save keeps the `reports.jsonl` line.[](source:incident)

@callout id=stubs level=note title="Folders that are notes only"
`scoring/`, `tests/`, `infra/`, `results/`, and `scripts/` each contain a README and no program. The scorer that exists is `watcher/score.py`. `agents/README.md` names `infra/docker-compose.qdrant.yml`, and that file is not in the tree. `docs/README.md` names a memory note that is also absent. The watcher scaling paragraph still has blank speed numbers.

## What can you re-run? {#rerun}

- [ ] From `loader/`, `python test_parse.py` prints `Lines checked: 100000`
- [ ] From `agents/`, `python test_reply.py` prints `reply checks passed`
- [ ] From `agents/`, `python test_incident.py` prints `incident checks passed`
- [ ] Kafka topics are `hdfs-logs`, `openstack-logs`, and `zookeeper-logs`
- [ ] A live watcher uses `--analyst http://localhost:8001` after both agents are up
