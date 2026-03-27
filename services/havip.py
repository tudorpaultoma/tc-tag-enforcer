"""
HAVIP (High Availability Virtual IP) Tag Enforcement

Scans all HAVIPs in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

HAVIP-specific extra tags:
- TaggerSubnet: Subnet ID
- TaggerVpc: VPC ID

QCS format: qcs::vpc:{region}::havip/{havip_id}
"""

import json
from typing import Dict, Tuple

HAVIP_EXTRA_TAGS = {
    "TaggerSubnet": "unknown",
    "TaggerVpc":    "unknown",
}


def _list_all_havips(region: str):
    """List all HAVIPs in a region via DescribeHaVips (paginated)."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    havips = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribeHaVipsRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeHaVips(req)
            batch = getattr(resp, "HaVipSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            havips.extend(batch)
            if len(havips) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_havips_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return havips


def enforce_havip_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all HAVIPs in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    havips = _list_all_havips(region)
    scanned = len(havips)
    enforced = 0

    for havip in havips:
        havip_id = getattr(havip, "HaVipId", "")
        if not havip_id:
            continue

        existing_tags = {}
        raw_tags = getattr(havip, "TagSet", []) or getattr(havip, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        subnet_id = getattr(havip, "SubnetId", "") or "unknown"
        vpc_id = getattr(havip, "VpcId", "") or "unknown"
        created_time = getattr(havip, "CreatedTime", "") or "unknown"

        required = {
            **default_tags,
            **HAVIP_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerSubnet": subnet_id,
            "TaggerVpc": vpc_id,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::vpc:{region}::havip/{havip_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "havip_enforced",
                "havip_id": havip_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "havip_enforce_failed",
                "havip_id": havip_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
