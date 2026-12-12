# Watcher (Samuel)

Reads log lines from Kafka, flags suspicious ones with simple rules, groups them by block and sends them in batches to the Analyst agent over A2A. Several watchers can run at once and share the partitions (one consumer group).

## Files

- `worker.py` - the watcher
- `rules.py` - rule words and grouping
- `sender.py` - sends batches to the Analyst
- `fake_analyst.py` - test Analyst, no LLM
- `score.py` - checks flagged blocks against the HDFS labels
- `find_rules.py` - shows which log patterns show up in problem blocks
- `MESSAGE_FORMAT.md` - batch and reply format (with Aryan)
- `Dockerfile`, `docker-compose.yml` - run watchers in Docker

## Setup

Kafka running and logs loaded (see `kafka/` and `loader/`), then:

```
pip install -r requirements.txt
pip install "google-adk[a2a]==2.15.1"
```

The HDFS labels are in `data/anomaly_label.csv`.

## Run

```
python worker.py w1                                    # dry run, batches go to output/
python worker.py w1 --topics hdfs-logs                 # one topic only (used for the scaling test)
python worker.py w1 --analyst http://localhost:8001    # send to the Analyst
uvicorn fake_analyst:a2a_app --host localhost --port 8001   # test Analyst
docker compose up --build --scale watcher=3                    # 3 watchers in Docker (start kafka/ first)
TOPICS=hdfs-logs docker compose up --build --scale watcher=3   # same, one topic only
```

Start `w2`, `w3` in other terminals to share the work. Ctrl+C stops a watcher, the others take over its partitions.

Reset before a new speed test:

```
docker exec kafka-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server kafka-1:19092 --group watchers --reset-offsets --to-earliest --all-topics --execute
```

## Rules and scoring

```
python find_rules.py ../data/hdfs_sample.log ../data/anomaly_label.csv
python score.py ../data/hdfs_sample.log ../data/anomaly_label.csv
cat output/flagged_w*.txt | sort -u > output/flagged_all.txt    # for Ahad
```

## Output (not uploaded)

- `output/flagged_<name>.txt` - flagged block IDs
- `output/answers_<name>.jsonl` - batches (dry run) or Analyst answers
- `output/unsent_<name>.jsonl` - blocks never answered
- `output/speed_<name>.csv` - lines per second

## AI use

I used Claude (Anthropic) as a coding assistant. The design comes from our team plan; I had Claude draft the first version of the code and tests, then I checked it and ran it on our sample.

| Date   | What                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Nov 29 | Drafted the watcher code and tests with Claude from our task sheet and the repo setup                                                                                                                                                                                                                                                                                                                                                                                                        |
| Nov 30 | Ran `score.py` on the sample: 63 of 313 problem blocks caught, 0 false alarms. Simple keywords only catch about 20%, rules need tuning                                                                                                                                                                                                                                                                                                                                                       |
| Dec 1  | Ran `find_rules.py`, added "empty packet" and "deleting block" to the rule words. Score went from 63 to 90 of 313 caught (2 false alarms, 97.8% of flags real). Most missed blocks have no bad line, the problem is a missing step, so line rules cannot see them                                                                                                                                                                                                                            |
| Dec 7  | Scaling test on hdfs-logs (6 partitions). 1 watcher: 100k lines at ~125k lines/sec, 92 flagged blocks. 3 watchers: 2 partitions each, 33,845 / 33,647 / 32,508 lines, 29 / 31 / 32 blocks, total exactly 100k and 92, so no loss and no duplicates. Stopping a watcher moved its partitions to the others. Same result in Docker with `docker compose up --scale watcher=3`, and stopping one container moved its partitions to the other two. The watcher is not the bottleneck, the LLM is |

| Dec 8 | Tested sending batches to fake_analyst.py over A2A: 13 batches, all answered, 0 unsent. worker.py now reads BATCH_SIZE and CALLS_PER_MIN from .env (merged from the agent-flow branch). With BATCH_SIZE=4 and CALLS_PER_MIN=1 the watcher sent 1 batch a minute, but on Ctrl+C it sent all waiting blocks at once. Fixed flush() so it also keeps to the limit: after 3 minutes 3 batches were sent and the other 81 blocks were saved to unsent, no burst |

| Dec 12 | On the full HDFS log the old words flagged 470,139 of 575,061 blocks and only 3% were real, because "deleting block", "warn" and plain "exception" also match normal HDFS lines (old blocks get deleted all the time, and "Got exception while serving" is harmless). Ran find_rules.py on the full log and kept only phrases that are 96-100% real. Full log: 11,140 of 16,838 problem blocks caught (66.2%), 234 false alarms, 97.9% of flags real. Sample: 71 of 313, 0 false alarms |