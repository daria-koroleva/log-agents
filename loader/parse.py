def extract_block_id(line):
    for word in line.split():
        if word.startswith("blk_"):
            return word.strip(".,:;")
    return None