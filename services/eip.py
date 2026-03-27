"""
EIP (Elastic IP) Tag Enforcement

Scans all EIPs in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

EIP-specific extra tags:
- TaggerType: EIP type (e.g. EIP, AnycastEIP, HighQualityEIP)
- TaggerLinkedResource: Bound instance ID or NONE

QCS format: qcs::cvm:{region}::eip/{eip_id}
(EIP uses 'cvm' service namespace in CAM/Tag)
"""

import json
from typing import Dict, Tuple

EIP_EXTRA_TAGS = {
    "TaggerType":           "EIP",
    "TaggerLinkedResource": "NONE",
}


def _list_all_eips(region: str):
    """List all EIPs in a region via DescribeAddresses (paginated)."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    eips = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribeAddressesRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeAddresses(req)
            batch = getattr(resp, "AddressSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            eips.extend(batch)
            if len(eips) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_eips_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return eips


def enforce_eip_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all EIPs in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    eips = _list_all_eips(region)
    scanned = len(eips)
    enforced = 0

    for eip in eips:
        eip_id = getattr(eip, "AddressId", "")
        if not eip_id:
            continue

        existing_tags = {}
        raw_tags = getattr(eip, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        eip_type = getattr(eip, "AddressType", "") or "EIP"
        instance_id = getattr(eip, "InstanceId", "") or ""
        created_time = getattr(eip, "CreatedTime", "") or "unknown"

        required = {
            **default_tags,
            **EIP_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerType": eip_type,
            "TaggerLinkedResource": instance_id if instance_id else "NONE",
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::cvm:{region}::eip/{eip_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "eip_enforced",
                "eip_id": eip_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "eip_enforce_failed",
                "eip_id": eip_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
