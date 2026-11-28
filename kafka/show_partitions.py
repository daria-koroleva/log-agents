from confluent_kafka import Consumer,TopicPartition
from confluent_kafka.admin import AdminClient

servers="localhost:29092,localhost:39092,localhost:49092"
admin=AdminClient({"bootstrap.servers":servers})
consumer=Consumer({"bootstrap.servers":servers,"group.id":"partition-report"})

topics=["hdfs-logs","openstack-logs","zookeeper-logs"]
metadata=admin.list_topics(timeout=10)
for topic in topics:
    print(topic)
    total=0
    partitions=metadata.topics[topic].partitions
    for p in sorted(partitions):
        leader=partitions[p].leader
        low,high=consumer.get_watermark_offsets(TopicPartition(topic,p))
        count=high-low
        total+=count
        print("  Partition",p,"- broker",leader,"-",count,"lines")
    print("  Total:",total)

consumer.close()