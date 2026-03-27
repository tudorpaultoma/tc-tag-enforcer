"""
TKE (Tencent Kubernetes Engine) Tag Enforcement

Scans all TKE clusters in a region and enforces required Tagger* tags.
Missing keys are added with default values; existing keys are never overwritten.

QCS format: qcs::tke:{region}::cluster/{cluster_id}
"""

import json
from typing import Dict, Tuple


def _list_all_clusters(region: str):
    """List all TKE clusters in a region via DescribeClusters (paginated)."""
    from index import make_tc_client
    from tencentcloud.tke.v20180525 import tke_client, models as tke_models

    client = make_tc_client("tke", tke_client.TkeClient, region)
    if not client:
        return []

    clusters = []
    offset = 0
    limit = 100
    while True:
        try:
            req = tke_models.DescribeClustersRequest()
            req.Offset = offset
            req.Limit = limit
            resp = client.DescribeClusters(req)
            batch = getattr(resp, "Clusters", []) or []
            total = getattr(resp, "TotalCount", 0) or 0
            clusters.extend(batch)
            if len(clusters) >= total or not batch:
                break
            offset += limit
        except Exception as e:
            print(json.dumps({
                "error": "list_tke_clusters_failed",
                "region": region,
                "message": str(e)
            }))
            break

    return clusters


def enforce_tke_tags(region: str, default_tags: Dict[str, str]) -> Tuple[int, int]:
    """Enforce tags on all TKE clusters in the given region."""
    from index import compute_missing_tags, tag_resource_qcs

    clusters = _list_all_clusters(region)
    scanned = len(clusters)
    enforced = 0

    for cluster in clusters:
        cluster_id = getattr(cluster, "ClusterId", "")
        if not cluster_id:
            continue

        existing_tags = {}
        # TKE returns tags in TagSpecification
        tag_spec = getattr(cluster, "TagSpecification", []) or []
        for spec in tag_spec:
            raw_tags = getattr(spec, "Tags", []) or []
            for t in raw_tags:
                key = getattr(t, "Key", "") or getattr(t, "TagKey", "")
                val = getattr(t, "Value", "") or getattr(t, "TagValue", "")
                if key:
                    existing_tags[key] = val

        missing = compute_missing_tags(existing_tags, {
            **default_tags,
            "TaggerOwner": "unknown",
            "TaggerCreated": getattr(cluster, "CreatedTime", "") or "unknown",
        })
        if not missing:
            continue

        qcs = f"qcs::tke:{region}::cluster/{cluster_id}"

        try:
            tag_resource_qcs(region, qcs, missing)
            enforced += 1
            print(json.dumps({
                "success": "tke_enforced",
                "cluster_id": cluster_id,
                "region": region,
                "tags_added": len(missing),
                "keys_added": [t["TagKey"] for t in missing]
            }))
        except Exception as e:
            print(json.dumps({
                "error": "tke_enforce_failed",
                "cluster_id": cluster_id,
                "region": region,
                "message": str(e)
            }))

    return scanned, enforced
