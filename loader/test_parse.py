from parse import extract_block_id

with open("../data/hdfs_sample.log") as f:
    lines=f.readlines()

print("First 3 block IDs:")
for line in lines[:3]:
    print(extract_block_id(line))

missing=0
for line in lines:
    if extract_block_id(line) is None:
        missing+=1

print("Lines checked:", len(lines))
print("Lines without a block ID:",missing)