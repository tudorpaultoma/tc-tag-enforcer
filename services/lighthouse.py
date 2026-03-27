"""
Lighthouse Tag Enforcement

Scans all Lighthouse instances and snapshots in a region and enforces
required Tagger* tags.  Missing keys are added with default values;
existing keys are never overwritten.

Lighthouse-specific extra tags (instances):
- TaggerAutoOff: YES (power management)
- TaggerAutoStart: NO

Lighthouse-specific extra tags (snapshots):
- TaggerSourceInstance: Source Lighthouse instance ID

QCS formats:
- Instance: qcs::lighthouse:{region}::instance/{lhins_id}
- Snapshot: qcs::lighthouse:{region}::snapshot/{lhsnap_id}
"""

import json
from typing import Dict, Tuple

LIGHTHOUSE_EXTRA_TAGS = {
    "TaggerAutoOff":   "YES",
    "TaggerAutoStart": "NO",
}

LIGHTHOUSE_SNAPSHOT_EXTRA_TAGS = {
    "TaggerSourceInstance": "unknown",
}

# Regions where the Lighthouse API returns UnsupportedRegion
_LIGHTHOUSE_UNSUPPORTED_REGIONS = {
    "ap-chongqing",
}


def _list_all_lighthouse_instances(region: str):
    """List all Lighthouse instances via DescribeInstances (paginated)."""
    from index import make_tc_client
    from tencentcloud.lighthouse.v20200324 import lighthouse_client, models as lh_models

    client = make_tc_client("lighthouse", lighthouse_client.LighthouseClient, region)
    if not client:
        return []

    instances = []
    offset = 0
    limit = 100
    while True:
        try:
            req = lh_models.DescribeInstancesRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeInstances(req)
            batch = getattr(resp, "InstanceSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            instances.extend(batch)
            if len(instances) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_lighthouse_instances_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return instances


def _list_all_lighthouse_snapshots(region: str):
    """List all Lighthouse snapshots via DescribeSnapshots (paginated)."""
    from index import make_tc_client
    from tencentcloud.lighthouse.v20200324 import lighthouse_client, models as lh_models

    client = make_tc_client("lighthouse", lighthouse_client.LighthouseClient, region)
    if not client:
        return []

    snapshots = []
    offset = 0
    limit = 100
    while True:
        try:
            req = lh_models.DescribeSnapshotsRequest()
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
                "error": "list_lighthouse_snapshots_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return snapshots


def enforce_lighthouse_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all Lighthouse instances in the given region."""
    if region in _LIGHTHOUSE_UNSUPPORTED_REGIONS:
        return 0, 0

    from index import compute_missing_tags, tag_resource_qcs

    instances = _list_all_lighthouse_instances(region)
    scanned = len(instances)
    enforced = 0

    for inst in instances:
        ins_id = getattr(inst, "InstanceId", "")
        if not ins_id:
            continue

        existing_tags = {}
        raw_tags = getattr(inst, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        created_time = getattr(inst, "CreatedTime", "") or "unknown"
        required = {
            **default_tags,
            **LIGHTHOUSE_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::lighthouse:{region}::instance/{ins_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "lighthouse_enforced",
                "instance_id": ins_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "lighthouse_enforce_failed",
                "instance_id": ins_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced


def enforce_lighthouse_snapshot_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all Lighthouse snapshots in the given region."""
    if region in _LIGHTHOUSE_UNSUPPORTED_REGIONS:
        return 0, 0

    from index import compute_missing_tags, tag_resource_qcs

    snapshots = _list_all_lighthouse_snapshots(region)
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

        instance_id = getattr(snap, "InstanceId", "") or "unknown"
        created_time = getattr(snap, "CreatedTime", "") or "unknown"

        required = {
            **default_tags,
            **LIGHTHOUSE_SNAPSHOT_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerSourceInstance": instance_id,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::lighthouse:{region}::snapshot/{snap_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "lighthouse_snapshot_enforced",
                "snap_id": snap_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "lighthouse_snapshot_enforce_failed",
                "snap_id": snap_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
