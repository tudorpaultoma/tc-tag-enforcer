"""
CBS (Cloud Block Storage) Tag Enforcement

Scans all CBS disks in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

CBS-specific extra tags:
- TaggerUsage: SYSTEM_DISK / DATA_DISK (derived from disk metadata)
- TaggerLinkedCVM: YES/NO (based on attachment state)

QCS format: qcs::cvm:{region}::volume/{disk_id}
(CBS uses 'cvm' service namespace in CAM/Tag)
"""

import json
from typing import Dict, Tuple

CBS_EXTRA_TAGS = {
    "TaggerUsage":     "unknown",
    "TaggerLinkedCVM": "NO",
}


def _list_all_disks(region: str):
    """List all CBS disks in a region via DescribeDisks (paginated)."""
    from index import make_tc_client
    from tencentcloud.cbs.v20170312 import cbs_client, models as cbs_models

    client = make_tc_client("cbs", cbs_client.CbsClient, region)
    if not client:
        return []

    disks = []
    offset = 0
    limit = 100
    while True:
        try:
            req = cbs_models.DescribeDisksRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeDisks(req)
            batch = getattr(resp, "DiskSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            disks.extend(batch)
            if len(disks) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_disks_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return disks


def enforce_cbs_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all CBS disks in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    disks = _list_all_disks(region)
    scanned = len(disks)
    enforced = 0

    for disk in disks:
        disk_id = getattr(disk, "DiskId", "")
        if not disk_id:
            continue

        # Build existing tags
        existing_tags = {}
        raw_tags = getattr(disk, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        # Build required tags with CBS-specific defaults
        disk_usage = getattr(disk, "DiskUsage", "") or "unknown"
        instance_id = getattr(disk, "InstanceId", "") or ""
        linked = "YES" if instance_id else "NO"
        created_time = getattr(disk, "CreateTime", "") or "unknown"

        required = {
            **default_tags,
            **CBS_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerUsage": disk_usage.upper() if disk_usage else "unknown",
            "TaggerLinkedCVM": linked,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::cvm:{region}::volume/{disk_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "cbs_enforced",
                "disk_id": disk_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "cbs_enforce_failed",
                "disk_id": disk_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
