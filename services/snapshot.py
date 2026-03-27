"""
CBS Snapshot Tag Enforcement

Scans all CBS snapshots in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

Snapshot-specific extra tags:
- TaggerSourceDisk: Source disk ID
- TaggerDiskUsage: SYSTEM_DISK / DATA_DISK

QCS format: qcs::cvm:{region}::snapshot/{snap_id}
(Snapshot uses 'cvm' service namespace in CAM/Tag)
"""

import json
from typing import Dict, Tuple

SNAPSHOT_EXTRA_TAGS = {
    "TaggerSourceDisk": "unknown",
    "TaggerDiskUsage":  "unknown",
}


def _list_all_snapshots(region: str):
    """List all CBS snapshots in a region via DescribeSnapshots (paginated)."""
    from index import make_tc_client
    from tencentcloud.cbs.v20170312 import cbs_client, models as cbs_models

    client = make_tc_client("cbs", cbs_client.CbsClient, region)
    if not client:
        return []

    snapshots = []
    offset = 0
    limit = 100
    while True:
        try:
            req = cbs_models.DescribeSnapshotsRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeSnapshots(req)
            batch = getattr(resp, "SnapshotSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            snapshots.extend(batch)
            if len(snapshots) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_snapshots_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return snapshots


def enforce_snapshot_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all CBS snapshots in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    snapshots = _list_all_snapshots(region)
    scanned = len(snapshots)
    enforced = 0

    for snap in snapshots:
        snap_id = getattr(snap, "SnapshotId", "")
        if not snap_id:
            continue

        existing_tags = {}
        raw_tags = getattr(snap, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        disk_id = getattr(snap, "DiskId", "") or "unknown"
        disk_usage = getattr(snap, "DiskUsage", "") or "unknown"
        created_time = getattr(snap, "CreatedTime", "") or getattr(snap, "CreateTime", "") or "unknown"

        required = {
            **default_tags,
            **SNAPSHOT_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerSourceDisk": disk_id,
            "TaggerDiskUsage": disk_usage.upper() if disk_usage else "unknown",
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::cvm:{region}::snapshot/{snap_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "snapshot_enforced",
                "snap_id": snap_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "snapshot_enforce_failed",
                "snap_id": snap_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
