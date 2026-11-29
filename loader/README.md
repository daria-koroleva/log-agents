# Loader

Sends the log files into Kafka.

## Before you start
- Kafka is running and the 3 topics exist (see `kafka/README.md`)
- Install the libraries once, from the log-agents folder: `pip install -r requirements.txt`

## Run
From this `loader` folder:
```
python loader.py
```

## What it sends
| File | Topic | Key |
|---|---|---|
| `data/hdfs_sample.log` | hdfs-logs | block ID |
| OpenStack logs | openstack-logs | none |
| Zookeeper.log | zookeeper-logs | none |

The OpenStack and Zookeeper files are not in the repo. If you don't have them, the loader skips them. The HDFS sample is enough for testing.
Running it again sends the data again. To start clean, see "Stop and restart" in `kafka/README.md`.
