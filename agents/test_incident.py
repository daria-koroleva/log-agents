# test_incident.py - checks the incident record, no Qdrant and no model
# Aryan. Drafted in Cursor.
# Prompt: "Check one report per block_id, the shape Ahad scores on."

import os

import incident
from incident import check_incident, make_incident, save_incident, search_incidents, time_of

incident.MOCK_PATH = os.path.join(os.path.dirname(__file__), "output", "incidents_mock_test.jsonl")
if os.path.exists(incident.MOCK_PATH):
    os.remove(incident.MOCK_PATH)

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
assert save_incident(good) is True

openstack = make_incident(
    {"block_id": "instance-abc", "severity": "low", "lines": ["2017-05-15 12:01:02 instance down"]},
    "The instance stopped answering.",
)
assert openstack["Source"] == "openstack"
assert openstack["Time"] == "2017-05-15 12:01:02"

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
assert save_incident(bad) is False

assert check_incident("nope") == ["record must be an object"]
found = search_incidents(["blk_1", "blk_missing"])
assert [item["block_id"] for item in found] == ["blk_1"]
assert search_incidents(["blk_missing"]) == []
assert time_of([]) == ""
os.remove(incident.MOCK_PATH)

print("incident checks passed")
