# Report paragraph: scaling the watcher workers

Samuel Israel

## How the watchers work

The watchers are small Python programs that read log lines from Kafka. Each one checks every line against a list of rule words. When a line matches, the watcher groups it with the other lines of the same HDFS block and later sends these blocks to the Analyst agent in batches. Each batch is JSON in the format we agreed on with the Analyst. It has a batch ID, the watcher name and, for every block, its ID, the rule words that matched and up to 20 flagged lines. The Analyst answers with a severity and a cause for each block. The batch size and the number of calls per minute can be changed in a settings file, so we can match whatever limit the LLM has.

All watchers are part of one Kafka consumer group. One of the brokers acts as the group coordinator. It decides with the watchers how the partitions are split, and it uses heartbeats to know which watchers are still alive. If a watcher joins, leaves or stops answering, the coordinator starts a rebalance and gives its partitions to the others.

To remember how far it got, a watcher commits its offsets to Kafka, which stores them in the `__consumer_offsets` topic. A watcher only commits once it has no blocks waiting to be sent. So if it crashes, the next watcher starts from the last commit and reads those lines again. Some lines can be handled twice but none get lost, which is called at-least-once processing. Each watcher also keeps to its own limit of calls per minute, even while it is shutting down. Blocks that are waiting stay in memory while Kafka holds the rest of the stream, and if the watcher is stopped normally they are written to a file so they are not lost.

## Tests and results

I tested this on my laptop with our 100,000-line HDFS sample (the hdfs-logs topic, 6 partitions). By the time of this test the sample had been loaded into Kafka seven times, so one watcher read 700,000 lines at about 130,000 lines per second. It still flagged 71 blocks, because the watcher counts a block once no matter how often its lines come back. So the watcher is not what slows the system down. The LLM is, because the free tier only allows a few blocks per minute.

Then I ran three watchers, first in separate terminals and then as Docker containers with `docker compose up --scale watcher=3`. I started the watchers first and then sent the sample in once more with the loader, so they read it live. Each watcher got two partitions and read about a third of the lines (33,647, 33,845 and 32,508). That adds up to exactly 100,000, and together they flagged the same 71 blocks as the single watcher. So no line was lost or read twice. It also shows no block was split between two watchers, since all lines of a block have the same key and go to the same partition. The terminal run and the Docker run gave the exact same numbers.

When a watcher joined, the coordinator split the partitions again right away. When I stopped one of the three, its partitions moved to the other two, and when I stopped a second one the last watcher took all six. In another test I restarted a watcher after a full run and it read 0 new lines, so it really did continue from its saved offsets. The same three watchers now run on our cloud VMs over the full dataset.

## Rules on the full HDFS log

The full HDFS log showed a problem we did not see on the sample. I had picked the first rule words using the sample, but on the full log they flagged 470,139 of the 575,061 blocks, and only 3% of those were real problems. The words "deleting block", "warn" and plain "exception" also show up in normal HDFS work. Old blocks get deleted all the time, and some warnings and exceptions are harmless.

I ran our pattern script (find_rules.py) on the full log and only kept phrases that almost always mean something went wrong, like "exception java", "empty packet", "timed out" and "addstoredblock request received". With these the watchers flag 11,374 blocks. They catch 11,140 of the 16,838 labelled problem blocks (66.2%) with 234 false alarms, so 97.9% of the flags are real. That is about 41 times fewer blocks going to the LLM than with the first rules. To check this, every watcher also writes the blocks it flags to a file, and a small script (score.py) compares them with the labels.

The blocks we still miss either have no unusual line at all, because the problem is a step that never happened, or only have lines that also appear in many normal blocks. A rule that looks at one line at a time cannot see the first kind, and flagging the second kind would bring the false alarms back.

---

**Course topics:** coordination (group coordinator, rebalancing and heartbeats) and fault tolerance (offsets as save points and at-least-once processing).
