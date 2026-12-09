"""Qdrant 3-node read-consistency experiment for COMP 6231.

Run before and after stopping one Qdrant container. Tests 1, quorum, majority, all. This script only reads
existing data. It intentionally reports observed results rather than assuming
that 'all' must fail when a replica goes offline.

Examples (Windows / PowerShell):
  python test_qdrant_consistency_updated.py --phase before
  docker stop qdrant-node1
  python test_qdrant_consistency_updated.py --phase after
  docker start qdrant-node1
  python test_qdrant_consistency_updated.py --phase recovered

Requires only Python 3.9+ standard library. No Qdrant client needed.
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

DEFAULT_POINT_ID = "4c9691c8-f768-4506-ac5c-760a81d31dfb"


def request_json(url, method="GET", payload=None, timeout=12):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            content = response.read().decode("utf-8", errors="replace")
            return {"http_status": response.status, "body": json.loads(content)}
    except HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            body = json.loads(raw)
        except ValueError:
            body = {"error": raw}
        return {"http_status": exc.code, "body": body}
    except (URLError, TimeoutError, OSError) as exc:
        return {"http_status": None, "error": str(exc)}


def point_read(base_url, collection, point_id, consistency):
    query = urlencode({"consistency": consistency, "timeout": 6})
    url = f"{base_url}/collections/{quote(collection, safe='')}/points?{query}"
    response = request_json(
        url,
        method="POST",
        payload={"ids": [point_id], "with_payload": True, "with_vector": False},
    )
    body = response.get("body", {})
    if response["http_status"] == 200 and isinstance(body, dict):
        points = body.get("result", [])
        if isinstance(points, list):
            response["matching_points"] = [p for p in points if str(p.get("id")) == point_id]
            response["point_found"] = bool(response["matching_points"])
            response["point_count"] = len(points)
    return response


def summarize_read(consistency, response):
    code = response.get("http_status")
    if code == 200:
        if response.get("point_found"):
            points = response.get("matching_points", [])
            print(f"  {consistency:8s}: HTTP 200 - POINT FOUND")
            print("            payload:", json.dumps(points[0].get("payload", {}), ensure_ascii=False))
        else:
            print(f"  {consistency:8s}: HTTP 200 - NO MATCHING POINT RETURNED")
    else:
        error = response.get("error") or response.get("body", {}).get("status") or response.get("body")
        print(f"  {consistency:8s}: HTTP {code} - ERROR: {str(error)[:300]}")


def main():
    parser = argparse.ArgumentParser(description="Qdrant read consistency experiment")
    parser.add_argument("--phase", choices=["before", "after", "recovered"], required=True)
    parser.add_argument("--url", default="http://127.0.0.1:6343", help="Surviving Qdrant endpoint (node 2 by default)")
    parser.add_argument("--collection", default="incidents")
    parser.add_argument("--point-id", default=DEFAULT_POINT_ID)
    parser.add_argument("--output-dir", default=".")
    args = parser.parse_args()

    base = args.url.rstrip("/")
    print("\nQdrant read-consistency test")
    print("Phase:", args.phase)
    print("Read endpoint:", base)
    print("Collection:", args.collection)
    print("Point ID:", args.point_id)

    cluster = request_json(f"{base}/cluster")
    shards = request_json(f"{base}/collections/{quote(args.collection, safe='')}/cluster")

    if cluster["http_status"] == 200:
        result = cluster.get("body", {}).get("result", {})
        print("\nCluster peer IDs:", list(result.get("peers", {}).keys()))
    else:
        print("\nCluster status unavailable:", cluster)

    if shards["http_status"] == 200:
        result = shards.get("body", {}).get("result", {})
        local = result.get("local_shards", [])
        remote = result.get("remote_shards", [])
        print("Shard replicas:")
        for item in local:
            print("  Local:", "shard", item.get("shard_id"), "state", item.get("state"))
        for item in remote:
            print("  Remote:", "shard", item.get("shard_id"), "peer", item.get("peer_id"), "state", item.get("state"))
    else:
        print("Shard status unavailable:", shards)

    print("\nRead tests:")
    reads = {}
    for mode in ("1", "quorum", "majority", "all"):
        reads[mode] = point_read(base, args.collection, args.point_id, mode)
        summarize_read(mode, reads[mode])

    # Repeat quorum reads during node failure to capture reliability evidence.
    quorum_repeat = []
    if args.phase == "after":
        print("\nAdditional quorum attempts (node 1 stopped):")
        for i in range(1, 6):
            result = point_read(base, args.collection, args.point_id, "quorum")
            succeeded = result.get("http_status") == 200 and result.get("point_found", False)
            quorum_repeat.append({"attempt": i, "success": succeeded, "response": result})
            print(f"  Attempt {i}: {'SUCCESS' if succeeded else 'FAILED'}")
        passed = sum(item["success"] for item in quorum_repeat)
        print(f"  Quorum results: {passed}/5 succeeded")

    output = {
        "phase": args.phase,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "endpoint": base,
        "collection": args.collection,
        "point_id": args.point_id,
        "cluster_status": cluster,
        "collection_shard_status": shards,
        "reads": reads,
        "quorum_repeat_after_failure": quorum_repeat,
    }
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / f"qdrant_consistency_{args.phase}.json"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nSaved results:", out_path.resolve())
    print("NOTE: Results are observations, not an assumption that 'all' must fail.")


if __name__ == "__main__":
    main()
