# How a log line moves through the whole project {#project}

Samuel's report is the current score. The 13 phrases catch **11,140** of **16,838** labelled problems (**66.2%**), with **234** false alarms, so **97.9%** of the flags are real. On the sample, one watcher read **700,000** lines at about **130,000** lines per second and flagged **71** blocks.

- Three watchers split one live load into 33,647, 33,845, and 32,508 lines, and flagged the same 71 blocks.
- The first rules flagged 470,139 of 575,061 blocks on the full log, and only about 3% were real.
- The new list sends about 41 times fewer blocks to the LLM.
- A watcher commits its offsets only when no blocks are waiting to be sent.

@answer scope="Watcher report · 13 phrases · full HDFS log"
@meta locale=en quality_profile=showcase
@source readme title="Team folders" path=README.md lines=9:24
@source loader title="Loader file list" path=loader/loader.py lines=34:39
@source parse title="Block id from a line" path=loader/parse.py lines=1:6
@source kafka title="Topic create commands" path=kafka/README.md lines=25:36
@source worker title="Watcher reads the batch from the environment" path=watcher/worker.py lines=51:53
@source rules title="Current phrase list" path=watcher/rules.py lines=9:9
@source score title="Score script" path=watcher/score.py lines=9:11
@source paragraph title="Watcher report paragraph" path=watcher/REPORT_PARAGRAPH.md lines=21:25
@source scaling title="Watcher scaling test" path=watcher/REPORT_PARAGRAPH.md lines=15:19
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
| step-watchers | Watchers | Group `watchers`. A line matches one of 13 phrases, then the batch goes to the Analyst. | system | watchers |
| step-analyst | Analyst | Port `8001`. Rates each block, then returns severity and a short cause. | system | analyst |
| step-groq | Groq | Model `qwen/qwen3.8-27b` for both agents. | system | groq |
| step-reporter | Reporter | Port `8002`. Runs in the background with `asyncio.create_task`. | system | reporter |
| step-qdrant | Qdrant | Search before the model call, save after the file, for HDFS rows only. | system | qdrant |
| step-reports | reports.jsonl | One row per `block_id`, written even if Qdrant fails. | system | reports |
| step-score | score.py | Compares flagged ids with the labels. The report's full-log score is 11,140 of 16,838. | system | score |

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
| line-watch | Watcher | A phrase hit groups the line by block id, instance id, or `topic:pN`. | line-path | watcher |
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
| run-grade | Score flags | `score.py` compares the flagged-block file with the labels. The report uses that comparison. | run-order | grade |

## What did the rules catch? {#rules}

A line is flagged when it contains one of the 13 phrases in `rules.py`, ignoring case. Plain `exception`, `warn`, and `deleting block` are not in this list. They matched normal HDFS lines.[](source:rules)

```text title="13 phrases in rules.py"
exception java
exception in receiveblock
exception writing block
error
fatal
fail
timeout
timed out
refused
interrupted
empty packet
addstoredblock request received
changing block file offset
```

The watcher still keeps at most 20 lines per block, waits at most 30 seconds, and gives up after 3 tries. Batch size and calls per minute come from the environment.[](source:worker)

```mermaid title="Watcher report, full HDFS log: 11,140 caught of 16,838"
pie showData
    title Problem blocks
    "Caught" : 11140
    "Missed" : 5708
```

The watchers flag 11,374 blocks. 11,140 of those are labelled problems and 234 are false alarms. 11,140 / 11,374 is 97.9%. 11,140 plus 5,708 missed is 16,838.[](source:paragraph)

| Check in the report | Result |
| --- | --- |
| One watcher, sample loaded 7 times | 700,000 lines, about 130,000 lines/sec, 71 blocks |
| Three watchers, one live load | 33,647 + 33,845 + 32,508 = 100,000 lines, same 71 blocks |
| Full log, current phrases | 11,140 of 16,838 caught, 234 false alarms {good:97.9% real} |
| Full log, first rules | 470,139 of 575,061 flagged, about 3% real {bad:Too wide} |

470,139 / 11,374 is about 41, so the new list sends about 41 times fewer blocks to the LLM. The three watchers now also run on the cloud VMs over the full dataset. A restarted watcher after a full run read 0 new lines.[](source:scaling)

## What do the agents add? {#agents}

The watcher contract stays the same. The Analyst adds severity and a cause of at most 12 words. The Reporter adds a Description and one saved row per `block_id`, which is what Ahad scores on.[](source:agentsnote)

`worker.py` reads `BATCH_SIZE` and `CALLS_PER_MIN` from the environment. A missing or invalid number falls back to 15 blocks and 10 calls a minute.[](source:worker)

| Where it is written | Blocks per batch | Calls per minute |
| --- | --- | --- |
| Code fallback | 15 {caution:Only if unset} | 10 |
| Latest commit example | 2 {good:Commit efa3827} | 1 |
| `docs/MESSAGE_FORMAT.md` | 4 | 1 |

A batch of 3 or 4 blocks often cuts the Analyst JSON, and every block in that batch becomes `Not assessed.` The agents HDFS run used batch size 2.

| Agents HDFS outcome | Count |
| --- | --- |
| Assessed | 69 |
| `Not assessed.` | 8 |

```text title="Agent unit tests, run from agents/ on 13 Dec 2026"
reply checks passed
incident checks passed
```

`test_reply.py` covers JSON shaping with no model call. `test_incident.py` covers the record shape with Qdrant mocked. The full agents writeup is `agents/DETAILED_REPORT.md`. That file was left as it is.[](source:report)

## Where does Qdrant live now? {#gaps}

Search and save import `memory.hdfs_shared_memory`, which calls `execute_with_failover` in `memory/shared_memory.py`. The nodes default to `localhost:6333`, `6343`, and `6353`. A failed search returns no similar incidents. A failed save keeps the `reports.jsonl` line.[](source:incident)

The local cluster file is `infra/docker-compose.qdrant.yml`. A cloud file is `infra/docker-compose.qdrant.cloud.yml`. `scoring/evaluation.py` scores predicted block ids against `data/anomaly_label.csv`.

## What can you re-run? {#rerun}

- [ ] From `loader/`, `python test_parse.py` prints `Lines checked: 100000`
- [ ] From `agents/`, `python test_reply.py` prints `reply checks passed`
- [ ] From `agents/`, `python test_incident.py` prints `incident checks passed`
- [ ] Kafka topics are `hdfs-logs`, `openstack-logs`, and `zookeeper-logs`
- [ ] A live watcher uses `--analyst http://localhost:8001` after both agents are up
