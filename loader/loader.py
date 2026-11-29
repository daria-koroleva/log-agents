import os  
from confluent_kafka import Producer
from parse import extract_block_id

producer=Producer({"bootstrap.servers":"localhost:29092,localhost:39092,localhost:49092"})

def send_file(path,topic,use_block_id):
    if not os.path.exists(path):                 
        print("File not found,skipping:",path)   
        return  
    count=0
    skipped=0
    with open(path,encoding="utf-8",errors="replace") as f:
        for line in f:
            line=line.strip()
            if line=="":
                skipped+=1
                continue
            if use_block_id:
                key=extract_block_id(line)
            else:
                key=None
            while True:
                try:
                    producer.produce(topic,key=key,value=line)
                    break
                except BufferError:
                    producer.poll(1)
            producer.poll(0)
            count+=1

    print("Sent",count,"lines from",path," to",topic,"-skipped",skipped)

send_file("../data/hdfs_sample.log","hdfs-logs",True)
send_file("../../loghub/openstack/openstack_normal1.log","openstack-logs",False)
send_file("../../loghub/openstack/openstack_normal2.log","openstack-logs",False)
send_file("../../loghub/openstack/openstack_abnormal.log","openstack-logs",False)
send_file("../../loghub/zookeeper/Zookeeper.log","zookeeper-logs",False)
producer.flush()