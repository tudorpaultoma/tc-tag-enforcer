#!/usr/bin/env python3
"""
SCF Tag Enforcer

Scheduled Tencent Cloud Serverless Cloud Function that scans existing resources
and enforces a consistent set of Tagger* tags across all supported services.

This is the enforcement companion to the tc-tagger-function (event-driven).
While the tagger applies tags at resource creation time, this enforcer runs on
a schedule (Timer trigger) and ensures that ALL resources carry the required
tag keys.  If a tag key already exists on a resource it is NOT overwritten;
only missing keys are added with default values.

Supported services (same scope as tc-tagger-function):
- CVM instances (ins-xxx)
- CDH dedicated hosts (cdh-xxx)
- CLB load balancers (lb-xxx)
- CBS disks (disk-xxx)
- CBS snapshots (snap-xxx)
- EIP elastic IPs (eip-xxx)
- ENI elastic network interfaces (eni-xxx)
- HAVIP high-availability virtual IPs (havip-xxx)
- NAT Gateway — public (nat-xxx) and private (intranat-xxx)
- CCN Cloud Connect Network (ccn-xxx)
- Lighthouse instances (lhins-xxx)
- Lighthouse snapshots (lhsnap-xxx)
- TKE clusters (cls-xxx)
- Auto Scaling groups (asg-xxx)
- Auto Scaling launch configurations (asc-xxx)

Author: Tudor Toma
Version: 1.2.1
License: GPL-3.0
"""

import os
import sys
import json
import traceback
from typing import List, Dict, Any, Optional

# Ensure vendored libraries are available for SCF runtime
THIS_DIR = os.path.dirname(__file__)
for path in (
    os.path.join(THIS_DIR, "package"),  # Local development dependencies
    "/var/user/package",                # SCF extracts ZIP here
    "/opt/python"                       # Layer path if ever used
):
    try:
        if path and path not in sys.path:
            sys.path.append(path)
    except Exception:
        pass

# Tencent Cloud SDKs
from tencentcloud.common import credential
from tencentcloud.tag.v20180813 import tag_client, models as tag_models

# Service enforcement handlers
from services.cvm import enforce_cvm_tags
from services.clb import enforce_clb_tags
from services.cbs import enforce_cbs_tags
from services.eip import enforce_eip_tags
from services.eni import enforce_eni_tags
from services.havip import enforce_havip_tags
from services.nat import enforce_nat_tags
from services.ccn import enforce_ccn_tags
from services.snapshot import enforce_snapshot_tags
from services.tke import enforce_tke_tags
from services.autoscaling import enforce_asg_tags, enforce_lc_tags
from services.lighthouse import enforce_lighthouse_tags, enforce_lighthouse_snapshot_tags

# ---------------------------------------------------------------------------
# Configuration from environment variables
# ---------------------------------------------------------------------------
# Default regions: all major Tencent Cloud regions
# Override via environment variable ENFORCE_REGIONS (comma-separated)
_DEFAULT_REGIONS = [
    "ap-bangkok", "ap-beijing", "ap-chengdu", "ap-chongqing", "ap-guangzhou",
    "ap-hongkong", "ap-jakarta", "ap-nanjing", "ap-seoul",
    "ap-shanghai", "ap-singapore", "ap-tokyo", "eu-frankfurt",
    "na-ashburn", "na-siliconvalley", "sa-saopaulo"
]

ENFORCE_REGIONS_RAW = os.getenv("ENFORCE_REGIONS", "").strip()
ENFORCE_REGIONS = (
    [r.strip() for r in ENFORCE_REGIONS_RAW.split(",") if r.strip()]
    if ENFORCE_REGIONS_RAW
    else _DEFAULT_REGIONS
)

# Default tag set — applied when a key is missing from a resource.
# Override via environment variable DEFAULT_TAGS (JSON object).
_DEFAULT_TAGS_RAW = os.getenv("DEFAULT_TAGS", "")
DEFAULT_TAGS: Dict[str, str] = {}
if _DEFAULT_TAGS_RAW:
    try:
        DEFAULT_TAGS = json.loads(_DEFAULT_TAGS_RAW)
    except Exception:
        pass

# Fallback: standard Tagger tag set matching tc-tagger-function defaults
# NOTE: TaggerOwner and TaggerCreated are NOT in this dict — they are
# extracted from each resource's real metadata by the service modules.
if not DEFAULT_TAGS:
    DEFAULT_TAGS = {
        "TaggerCanDelete": "YES",
        "TaggerTTL":       "3",
        "TaggerProject":   "n/a",
    }

# Global services are scanned once (first region in list) not per-region.
# CCN is global — the same CCNs appear regardless of which region you query.
GLOBAL_SERVICES = {"ccn"}

# Optional: comma-separated list of services to enforce.
# If empty, all services are enforced.
ENFORCE_SERVICES = [
    s.strip().lower()
    for s in (os.getenv("ENFORCE_SERVICES") or "").split(",")
    if s.strip()
]


# ---------------------------------------------------------------------------
# Shared utilities — used by index.py and imported by service modules
# ---------------------------------------------------------------------------

def _build_cred():
    """Build TencentCloud credentials from env or CVM role metadata."""
    sid = os.getenv("TENCENTCLOUD_SECRETID") or os.getenv("TENCENTCLOUD_SECRET_ID")
    sk  = os.getenv("TENCENTCLOUD_SECRETKEY") or os.getenv("TENCENTCLOUD_SECRET_KEY")
    tok = os.getenv("TENCENTCLOUD_SESSIONTOKEN") or os.getenv("TENCENTCLOUD_SESSION_TOKEN")
    if sid and sk:
        return credential.Credential(sid, sk, tok or "")
    try:
        cred = credential.CVMRoleCredential()
        if getattr(cred, "get_secret_id")() and getattr(cred, "get_secret_key")():
            return cred
    except Exception:
        pass
    return None


def make_tc_client(service_key: str, client_cls, region: str):
    """Create a TencentCloud API client with proper HTTP profile."""
    from tencentcloud.common.profile.client_profile import ClientProfile
    from tencentcloud.common.profile.http_profile import HttpProfile

    http_profile = HttpProfile()
    http_profile.endpoint = f"{service_key}.tencentcloudapi.com"
    client_profile = ClientProfile(httpProfile=http_profile)

    cred = _build_cred()
    if not cred:
        print(json.dumps({
            "error": "tc_sdk_creds_missing",
            "service": service_key,
            "region": region
        }))
        return None
    return client_cls(cred, region, client_profile)


def make_tag_client(region: str):
    """Create a Tag API client for the specified region."""
    cred = _build_cred()
    if not cred:
        return None
    return tag_client.TagClient(cred, region)


def get_resource_tags(region: str, qcs: str) -> Dict[str, str]:
    """
    Retrieve existing tags for a resource via its QCS.
    Returns a dict of {TagKey: TagValue}.
    """
    client = make_tag_client(region)
    if not client:
        return {}
    try:
        req = tag_models.DescribeResourceTagsByResourceIdsExRequest()
        req.ResourceList = [qcs]
        resp = client.DescribeResourceTagsByResourceIdsEx(req)
        rows = getattr(resp, "Rows", []) or []
        tags = {}
        for row in rows:
            key = getattr(row, "TagKey", "")
            val = getattr(row, "TagValue", "")
            if key:
                tags[key] = val
        return tags
    except Exception:
        # Fallback: try the simpler API
        pass

    try:
        req2 = tag_models.DescribeResourcesByTagsRequest()
        resp2 = client.DescribeResourcesByTags(req2)
    except Exception:
        pass

    return {}


def tag_resource_qcs(region: str, qcs: str, tags: List[Dict[str, str]]) -> None:
    """Apply tags to a resource using its QCS identifier."""
    client = make_tag_client(region)
    if not client:
        raise RuntimeError(f"Cannot create tag client for region {region}")
    req = tag_models.TagResourcesRequest()
    req.ResourceList = [qcs]
    req.Tags = tags
    try:
        client.TagResources(req)
    except Exception as e:
        print(json.dumps({
            "error": "tag_api_call_failed",
            "qcs": qcs,
            "region": region,
            "message": str(e)
        }))
        raise


def compute_missing_tags(
    existing_tags: Dict[str, str],
    required_tags: Dict[str, str]
) -> List[Dict[str, str]]:
    """
    Compare existing tags against the required set.
    Returns a list of {TagKey, TagValue} dicts for keys that are MISSING.
    Existing keys are never overwritten.
    """
    missing = []
    for key, default_value in required_tags.items():
        if key not in existing_tags:
            missing.append({"TagKey": key, "TagValue": default_value})
    return missing


def enforce_tags_on_resource(
    region: str,
    qcs: str,
    required_tags: Dict[str, str],
    resource_label: str = ""
) -> bool:
    """
    Core enforcement logic for a single resource.
    1. Fetch existing tags
    2. Compute missing keys
    3. Apply only the missing keys (never overwrite)
    Returns True if any tags were applied, False if already compliant.
    """
    existing = get_resource_tags(region, qcs)
    missing = compute_missing_tags(existing, required_tags)

    if not missing:
        return False  # Already compliant

    try:
        tag_resource_qcs(region, qcs, missing)
        print(json.dumps({
            "success": "tags_enforced",
            "resource": resource_label or qcs,
            "region": region,
            "tags_added": len(missing),
            "keys_added": [t["TagKey"] for t in missing]
        }))
        return True
    except Exception as e:
        print(json.dumps({
            "error": "enforce_failed",
            "resource": resource_label or qcs,
            "region": region,
            "message": str(e)
        }))
        return False


# ---------------------------------------------------------------------------
# Main SCF handler — Timer trigger entry point
# ---------------------------------------------------------------------------

def main_handler(event, context):
    """
    SCF handler entry point (Timer trigger).

    Scans all supported services across configured regions and enforces
    that the Tagger* tag set is present on every resource.
    """
    cred = _build_cred()
    if not cred:
        return {
            "status": "error",
            "error": "No credentials available — attach an execution role"
        }

    print(json.dumps({
        "step": "enforcer_start",
        "regions": ENFORCE_REGIONS,
        "default_tags": DEFAULT_TAGS,
        "services_filter": ENFORCE_SERVICES or "ALL"
    }))

    results = {}
    total_scanned = 0
    total_enforced = 0
    errors = []

    # Service registry: (key, handler_fn)
    service_registry = [
        ("cvm",        enforce_cvm_tags),
        ("clb",        enforce_clb_tags),
        ("cbs",        enforce_cbs_tags),
        ("snapshot",   enforce_snapshot_tags),
        ("eip",        enforce_eip_tags),
        ("eni",        enforce_eni_tags),
        ("havip",      enforce_havip_tags),
        ("nat",        enforce_nat_tags),
        ("ccn",        enforce_ccn_tags),
        ("tke",        enforce_tke_tags),
        ("asg",        enforce_asg_tags),
        ("lc",         enforce_lc_tags),
        ("lighthouse", enforce_lighthouse_tags),
        ("lighthouse_snapshot", enforce_lighthouse_snapshot_tags),
    ]

    # Track which global services have already been scanned
    global_done = set()

    for region in ENFORCE_REGIONS:
        region_results = {}
        for svc_key, handler in service_registry:
            # Skip if service filter is active and this service isn't included
            if ENFORCE_SERVICES and svc_key not in ENFORCE_SERVICES:
                continue

            # Global services: scan once using the first region, skip for rest
            if svc_key in GLOBAL_SERVICES:
                if svc_key in global_done:
                    region_results[svc_key] = {"skipped": "global_already_scanned"}
                    continue
                global_done.add(svc_key)

            try:
                scanned, enforced = handler(region, DEFAULT_TAGS)
                total_scanned += scanned
                total_enforced += enforced
                region_results[svc_key] = {
                    "scanned": scanned,
                    "enforced": enforced
                }
                print(json.dumps({
                    "step": f"enforce_{svc_key}",
                    "region": region,
                    "scanned": scanned,
                    "enforced": enforced
                }))
            except Exception as e:
                err_msg = f"{svc_key}/{region}: {str(e)}"
                errors.append(err_msg)
                print(json.dumps({
                    "error": f"enforce_{svc_key}_failed",
                    "region": region,
                    "message": str(e),
                    "traceback": traceback.format_exc()
                }))
                region_results[svc_key] = {"error": str(e)}

        results[region] = region_results

    summary = {
        "status": "ok",
        "total_scanned": total_scanned,
        "total_enforced": total_enforced,
        "regions": results,
        "errors": errors
    }

    print(json.dumps({"step": "enforcer_complete", "summary": summary}))
    return summary


if __name__ == "__main__":
    # Local test
    print(json.dumps(main_handler({}, None), indent=2))
