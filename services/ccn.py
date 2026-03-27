"""
CCN (Cloud Connect Network) Tag Enforcement

Scans all CCN instances and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

CCN-specific extra tags:
- TaggerCcnName: CCN instance name

QCS format: qcs::vpc:{region}::ccn/{ccn_id}
Note: CCN is global but Tag API requires a region parameter.
"""

import json
from typing import Dict, Tuple

CCN_EXTRA_TAGS = {
    "TaggerCcnName": "unknown",
}


def _list_all_ccns(region: str):
    """List all CCN instances via DescribeCcns (paginated)."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    ccns = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribeCcnsRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeCcns(req)
            batch = getattr(resp, "CcnSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            ccns.extend(batch)
            if len(ccns) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_ccns_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return ccns


def enforce_ccn_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all CCN instances."""
    from index import compute_missing_tags, tag_resource_qcs

    ccns = _list_all_ccns(region)
    scanned = len(ccns)
    enforced = 0

    for ccn in ccns:
        ccn_id = getattr(ccn, "CcnId", "")
        if not ccn_id:
            continue

        existing_tags = {}
        raw_tags = getattr(ccn, "TagSet", []) or getattr(ccn, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        ccn_name = getattr(ccn, "CcnName", "") or "unknown"
        created_time = getattr(ccn, "CreateTime", "") or "unknown"

        required = {
            **default_tags,
            **CCN_EXTRA_TAGS,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
            "TaggerCcnName": ccn_name,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::vpc:{region}::ccn/{ccn_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "ccn_enforced",
                "ccn_id": ccn_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "ccn_enforce_failed",
                "ccn_id": ccn_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
