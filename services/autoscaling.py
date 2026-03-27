"""
Auto Scaling (AS) Tag Enforcement

Scans all Auto Scaling Groups and Launch Configurations in a region and
enforces required Tagger* tags.  Missing keys are added with default values;
existing keys are never overwritten.

QCS formats:
- Scaling group:  qcs::as:{region}::auto-scaling-group/{asg_id}
- Launch config:  qcs::as:{region}::launch-configuration/{asc_id}
"""

import json
from typing import Dict, Tuple


def _list_all_asgs(region: str):
    """List all Auto Scaling Groups via DescribeAutoScalingGroups (paginated)."""
    from index import make_tc_client
    from tencentcloud.autoscaling.v20180419 import autoscaling_client, models as as_models

    client = make_tc_client("as", autoscaling_client.AutoscalingClient, region)
    if not client:
        return []

    groups = []
    offset = 0
    limit = 100
    while True:
        try:
            req = as_models.DescribeAutoScalingGroupsRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeAutoScalingGroups(req)
            batch = getattr(resp, "AutoScalingGroupSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            groups.extend(batch)
            if len(groups) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_asgs_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return groups


def _list_all_launch_configs(region: str):
    """List all Launch Configurations via DescribeLaunchConfigurations (paginated)."""
    from index import make_tc_client
    from tencentcloud.autoscaling.v20180419 import autoscaling_client, models as as_models

    client = make_tc_client("as", autoscaling_client.AutoscalingClient, region)
    if not client:
        return []

    configs = []
    offset = 0
    limit = 100
    while True:
        try:
            req = as_models.DescribeLaunchConfigurationsRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeLaunchConfigurations(req)
            batch = getattr(resp, "LaunchConfigurationSet", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            configs.extend(batch)
            if len(configs) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_launch_configs_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return configs


def enforce_asg_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all Auto Scaling Groups in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    groups = _list_all_asgs(region)
    scanned = len(groups)
    enforced = 0

    for grp in groups:
        asg_id = getattr(grp, "AutoScalingGroupId", "")
        if not asg_id:
            continue

        existing_tags = {}
        raw_tags = getattr(grp, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        missing = compute_missing_tags(existing_tags, {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": getattr(grp, "CreatedTime", "") or "unknown",
        })
        if not missing:
            continue

        qcs = f"qcs::as:{region}::auto-scaling-group/{asg_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "asg_enforced",
                "asg_id": asg_id,
                "region": region,
                "tags_added": len(missing)
            }))
        except Exception as e:
            print(json.dumps({
                "error": "asg_enforce_failed",
                "asg_id": asg_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced


def enforce_lc_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all Launch Configurations in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    configs = _list_all_launch_configs(region)
    scanned = len(configs)
    enforced = 0

    for lc in configs:
        lc_id = getattr(lc, "LaunchConfigurationId", "")
        if not lc_id:
            continue

        existing_tags = {}
        raw_tags = getattr(lc, "Tags", []) or []
        for t in raw_tags:
            key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
            val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
            if key:
                existing_tags[key] = val

        missing = compute_missing_tags(existing_tags, {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": getattr(lc, "CreatedTime", "") or "unknown",
        })
        if not missing:
            continue

        qcs = f"qcs::as:{region}::launch-configuration/{lc_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "lc_enforced",
                "lc_id": lc_id,
                "region": region,
                "tags_added": len(missing)
            }))
        except Exception as e:
            print(json.dumps({
                "error": "lc_enforce_failed",
                "lc_id": lc_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
