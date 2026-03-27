"""
CLB (Cloud Load Balancer) Tag Enforcement

Scans all CLB instances in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

QCS format: qcs::clb:{region}::clb/{lb_id}
"""

import json
from typing import Dict, Tuple


def _list_all_clbs(region: str):
    """List all CLB instances in a region via DescribeLoadBalancers (paginated)."""
    from index import make_tc_client
    from tencentcloud.clb.v20180317 import clb_client, models as clb_models

    client = make_tc_client("clb", clb_client.ClbClient, region)
    if not client:
        return []

    clbs = []
    offset = 0
    limit = 100
    while True:
        try:
            req = clb_models.DescribeLoadBalancersRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeLoadBalancers(req)
            batch = getattr(resp, "LoadBalancerSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            clbs.extend(batch)
            if len(clbs) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_clbs_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return clbs


def enforce_clb_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all CLB instances in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    clbs = _list_all_clbs(region)
    scanned = len(clbs)
    enforced = 0

    for lb in clbs:
        lb_id = getattr(lb, "LoadBalancerId", "")
        if not lb_id:
            continue

        existing_tags = {}
        raw_tags = getattr(lb, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "TagKey", "") or getattr(t, "Key", "")
            val = getattr(t, "TagValue", "") or getattr(t, "Value", "")
            if key:
                existing_tags[key] = val

        # Extract real metadata
        created_time = getattr(lb, "CreateTime", "") or "unknown"

        required = {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::clb:{region}::clb/{lb_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "clb_enforced",
                "lb_id": lb_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "clb_enforce_failed",
                "lb_id": lb_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
