# Multi-Agent Log Monitoring (Team 2)
 
A team of AI agents that reads logs from real distributed systems, finds problems and writes short incident reports.
 
**Stack:** Kafka (3 brokers), Google ADK + A2A, Gemini, Qdrant, Docker, Cloud VMs
 
**Data:** Loghub - HDFS, OpenStack, Zookeeper (about 1.9 GB), from Zenodo (CC BY 4.0)
 
## Folders
 
| Folder | What goes here | Owner |
|---|---|---|
| `kafka/` | Kafka cluster (3 brokers), topics, partition report | Daria |
| `loader/` | Loader that sends log lines into Kafka | Daria |
| `scripts/` | Download the data, make the sample | Daria |
| `tests/` | Replication settings, broker failure test | Thomas |
| `watcher/` | Watchers that flag suspicious lines | Samuel |
| `agents/` | Analyst and Reporter agents (ADK + A2A) | Aryan |
| `memory/` | Qdrant cluster, save and search incidents | Ahad |
| `scoring/` | Score against the HDFS labels | Ahad |
| `infra/` | Cloud VM setup | Everyone |
| `docs/` | Message format, notes | Everyone |
| `results/` | Numbers and outputs for the report | Everyone |
| `data/` | Only the 100k-line sample | Daria |
 
## Rules
 
- Never upload API keys. Put your Gemini key in a file called `.env`
- Never upload the full dataset. Only `data/hdfs_sample.log` goes in the repo
- Work in your own folder
- Always run `git pull` before you start working
