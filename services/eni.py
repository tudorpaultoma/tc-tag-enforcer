"""
ENI (Elastic Network Interface) Tag Enforcement

Scans all ENIs in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

ENI-specific extra tags:
- TaggerLinkedResource: Bound CVM instance ID or NONE

QCS format: qcs::vpc:{region}::eni/{eni_id}
"""

import json
from typing import Dict, Tuple

ENI_EXTRA_TAGS = {
    "TaggerLinkedResource": "NONE",
}


def _list_all_enis(region: str):
    """List all ENIs in a region via DescribeNetworkInterfaces (paginated)."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    enis = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribeNetworkInterfacesRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeNetworkInterfaces(req)
            batch = getattr(resp, "NetworkInterfaceSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            enis.extend(batch)
            if len(enis) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_enis_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return enis


def enforce_eni_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all ENIs in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    enis = _list_all_enis(region)
    scanned = len(enis)
    enforced = 0

    for eni in enis:
        eni_id = getattr(eni, "NetworkInterfaceId", "")
        if not eni_id:
            continue

        existing_tags = {}
        raw_tags = getattr(eni, "TagSet", []) or getattr(eni, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        attachment = getattr(eni, "Attachment", None)
        instance_id = getattr(attachment, "InstanceId", "") if attachment else ""
        created_time = getattr(eni, "CreatedTime", "") or "unknown"

        required = {
            **default_tags,
            **ENI_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerLinkedResource": instance_id if instance_id else "NONE",
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::vpc:{region}::eni/{eni_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "eni_enforced",
                "eni_id": eni_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "eni_enforce_failed",
                "eni_id": eni_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
