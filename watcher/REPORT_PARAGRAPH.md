# Report paragraph: scaling the watcher workers (draft)

---

**Scaling the watcher workers.** The watchers are lightweight Python workers that read log lines from Kafka, flag suspicious lines with simple keyword rules and group them by HDFS block before passing them to the Analyst agent in batches of up to 15 blocks. All watchers join one Kafka consumer group. One broker acts as the group coordinator: it assigns the 6 partitions of each log topic (HDFS, OpenStack, Zookeeper) to the active watchers, tracks them through heartbeats, and starts a rebalance when a watcher joins, leaves or stops responding, handing its partitions to the remaining watchers. Each watcher stores its progress as committed offsets, which Kafka keeps in its internal `__consumer_offsets` topic. A watcher commits only after its flagged blocks have been handed on, so after a crash the next owner of a partition re-reads at most the lines since the last commit: lines may be processed twice, but none are lost (at-least-once processing). Because the LLM has a call limit, watchers cap their requests per minute; unsent blocks wait in memory while Kafka buffers the incoming stream.

On the [100,000-line HDFS sample / full dataset], one watcher processed [X] lines per second, while three watchers together processed [Y] lines per second ([Y/X]× faster). [If below 3×: all three watchers ran on one laptop and shared its CPU and disk.] When one of three watchers was stopped, its partitions were reassigned to the other two within [Z] seconds and processing continued. With the rules [list the final words], the watchers flagged [F] blocks, catching [C] of the [R] labelled problem blocks with [A] false alarms.

---

**Course topic:** coordination (group coordinator, rebalancing, heartbeats), plus fault tolerance (offsets as save points, at-least-once processing).