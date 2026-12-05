# test_incident.py - checks the incident record and the Qdrant call shape, no cluster and no model
# Aryan. Drafted in Cursor.
# Prompt: "Check one report per block_id, the shape Ahad scores on."

import incident
from incident import check_incident, make_incident, save_incident, search_incidents, time_of


class Store:
    def __init__(self):
        self.saved = []

    def save_hdfs_incident(self, block_id, logs, analysis, severity, incident_id=None):
        self.saved.append((block_id, list(logs), analysis, severity))
        return "id-1"

    def find_similar_hdfs_incidents(self, logs, limit=5, **kwargs):
        return [{
            "block_id": "blk_9",
            "analysis": "An earlier copy also timed out.",
            "severity": "medium",
        }][:limit]


store = Store()
incident.hdfs_memory = lambda: store

block = {
    "block_id": "blk_1",
    "severity": "high",
    "cause": "Disk failed while the block was copied.",
    "reasons": ["error"],
    "lines": ["081109 203615 148 WARN dfs.DataNode: blk_1 failed"],
}
good = make_incident(
    block,
    "Disk failed while the block was copied.",
    [{"block_id": "blk_9", "Severity": "medium", "Description": "An earlier copy also timed out."}],
)
assert good["block_id"] == "blk_1"
assert good["Source"] == "hdfs"
assert good["Time"] == "2008-11-09 20:36:15"
assert good["Severity"] == "high"
assert good["Description"].startswith("Disk failed")
assert good["similar_incidents"][0]["block_id"] == "blk_9"
assert "batch_id" not in good
assert check_incident(good) == []
assert save_incident(good, block["lines"]) is True
assert store.saved == [(
    "blk_1",
    ["081109 203615 148 WARN dfs.DataNode: blk_1 failed"],
    "Disk failed while the block was copied.",
    "high",
)]

openstack = make_incident(
    {"block_id": "instance-abc", "severity": "low", "lines": ["2017-05-15 12:01:02 instance down"]},
    "The instance stopped answering.",
)
assert openstack["Source"] == "openstack"
assert openstack["Time"] == "2017-05-15 12:01:02"
assert save_incident(openstack, ["2017-05-15 12:01:02 instance down"]) is True
assert len(store.saved) == 1

zk = make_incident(
    {"block_id": "zookeeper-logs:p3", "severity": "medium", "lines": []},
    "The partition logged an error.",
)
assert zk["Source"] == "zookeeper-logs"
assert zk["Time"] == ""
assert check_incident(zk) == []

bad = dict(good)
bad["Severity"] = "urgent"
bad["Description"] = ""
bad["similar_incidents"] = ["blk_9"]
problems = check_incident(bad)
assert any("Severity" in item for item in problems)
assert any("Description" in item for item in problems)
assert any("block_id" in item for item in problems)
assert save_incident(bad, block["lines"]) is False
assert len(store.saved) == 1
assert save_incident(good, []) is False

assert check_incident("nope") == ["record must be an object"]
found = search_incidents(block["lines"])
assert found[0]["block_id"] == "blk_9"
assert found[0]["Severity"] == "medium"
assert found[0]["Description"].startswith("An earlier copy")
assert check_incident(found[0]) == []
assert search_incidents([]) == []
assert time_of([]) == ""

print("incident checks passed")
