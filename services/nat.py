"""
NAT Gateway Tag Enforcement

Scans all public and private NAT Gateways in a region and enforces
required Tagger* tags.  Missing keys are added with default values;
existing keys are never overwritten.

QCS formats:
- Public:  qcs::vpc:{region}::nat/{nat_id}
- Private: qcs::vpc:{region}::intranat/{intranat_id}
"""

import json
from typing import Dict, Tuple


def _list_public_nats(region: str):
    """List all public NAT Gateways via DescribeNatGateways (paginated)."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    nats = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribeNatGatewaysRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeNatGateways(req)
            batch = getattr(resp, "NatGatewaySet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            nats.extend(batch)
            if len(nats) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_public_nats_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return nats


def _list_private_nats(region: str):
    """List all private NAT Gateways via DescribePrivateNatGateways."""
    from index import make_tc_client
    from tencentcloud.vpc.v20170312 import vpc_client, models as vpc_models

    client = make_tc_client("vpc", vpc_client.VpcClient, region)
    if not client:
        return []

    nats = []
    offset = 0
    limit = 100
    while True:
        try:
            req = vpc_models.DescribePrivateNatGatewaysRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribePrivateNatGateways(req)
            batch = getattr(resp, "PrivateNatGatewaySet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            nats.extend(batch)
            if len(nats) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_private_nats_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return nats


def enforce_nat_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all NAT Gateways (public + private) in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    scanned = 0
    enforced = 0

    # --- Public NAT Gateways ---
    public_nats = _list_public_nats(region)
    scanned += len(public_nats)

    for nat in public_nats:
        nat_id = getattr(nat, "NatGatewayId", "")
        if not nat_id:
            continue

        existing_tags = {}
        raw_tags = getattr(nat, "TagSet", []) or getattr(nat, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        created_time = getattr(nat, "CreatedTime", "") or "unknown"
        required = {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::vpc:{region}::nat/{nat_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "nat_public_enforced",
                "nat_id": nat_id,
                "region": region,
                "tags_added": len(missing)
            }))
        except Exception as e:
            print(json.dumps({
                "error": "nat_public_enforce_failed",
                "nat_id": nat_id,
                "region": region,
                "message": str(e)
            }))

    # --- Private NAT Gateways ---
    private_nats = _list_private_nats(region)
    scanned += len(private_nats)

    for nat in private_nats:
        nat_id = getattr(nat, "NatGatewayId", "")
        if not nat_id:
            continue

        existing_tags = {}
        raw_tags = getattr(nat, "TagSet", []) or getattr(nat, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        created_time = getattr(nat, "CreatedTime", "") or "unknown"
        required = {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": created_time,
        }

        missing = compute_missing_tags(existing_tags, required)
        if not missing:
            continue

        qcs = f"qcs::vpc:{region}::intranat/{nat_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "nat_private_enforced",
                "nat_id": nat_id,
                "region": region,
                "tags_added": len(missing)
            }))
        except Exception as e:
            print(json.dumps({
                "error": "nat_private_enforce_failed",
                "nat_id": nat_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
