from confluent_kafka import Producer
from parse import extract_block_id

producer=Producer({"bootstrap.servers":"localhost:29092,localhost:39092,localhost:49092"})

count=0
with open("../data/hdfs_sample.log") as f:
    for line in f:
        line=line.strip()
        block_id=extract_block_id(line)
        while True:
            try:
                producer.produce("hdfs-logs",key=block_id,value=line)
                break
            except BufferError:
                producer.poll(1)
        producer.poll(0)
        count+=1

producer.flush()
print("Sent",count,"lines to hdfs-logs")