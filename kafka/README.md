\# Kafka



\## Before you start

\- Docker Desktop is running

\- Get the latest files: `git pull`



\## 1. Start the 3 brokers

Run in this `kafka` folder. Docker downloads Kafka the first time, nothing to install.

```

docker compose up -d

```



\## 2. Create the 3 topics

6 partitions each. Only needed once.

```

docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:19092 --create --topic hdfs-logs --partitions 6 --replication-factor 1

docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:19092 --create --topic openstack-logs --partitions 6 --replication-factor 1

docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:19092 --create --topic zookeeper-logs --partitions 6 --replication-factor 1

```



\## 3. Check the topics

```

docker exec kafka-1 /opt/kafka/bin/kafka-topics.sh --bootstrap-server kafka-1:19092 --list

```



\## Stop and restart

| Command | What it does |

|---|---|

| `docker compose stop` | Pause Kafka, keeps the topics |

| `docker compose start` | Start it again |

| `docker compose down` | Delete everything, topics too (create them again) |

