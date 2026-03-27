# SCF Tag Enforcer

Scheduled Tencent Cloud Serverless Cloud Function (SCF) that scans existing resources and **enforces consistent Tagger\* tags** across all supported services. This is the enforcement companion to [tc-tagger-function](https://github.com/tudorpaultoma/tc-tagger-function).

## How It Works

```
Timer Trigger (cron) → SCF Tag Enforcer → Scan All Resources → Apply Missing Tags
                                            ↓
                              Check existing tags on each resource
                              If tag key exists → SKIP (never overwrite)
                              If tag key missing → ADD with default value
```

While the **tagger function** applies tags at resource creation time (event-driven via CloudAudit), the **tag enforcer** runs on a schedule and ensures that ALL resources carry the required tag keys — catching anything the tagger missed, resources created before the tagger was deployed, or tags that were manually removed.

## Supported Services

| Service | Resource Type | ID Prefix | QCS Namespace |
|---------|--------------|-----------|---------------|
| CVM (Cloud Virtual Machine) | Instances | `ins-` | `cvm` |
| CDH (Dedicated Host) | Hosts | `cdh-` | `cvm` |
| CLB (Cloud Load Balancer) | Load Balancers | `lb-` | `clb` |
| CBS (Cloud Block Storage) | Disks | `disk-` | `cvm` |
| CBS Snapshot | Snapshots | `snap-` | `cvm` |
| EIP (Elastic IP) | Addresses | `eip-` | `cvm` |
| ENI (Elastic Network Interface) | Interfaces | `eni-` | `vpc` |
| HAVIP (HA Virtual IP) | HAVIPs | `havip-` | `vpc` |
| NAT Gateway (Public) | NAT Gateways | `nat-` | `vpc` |
| NAT Gateway (Private) | Private NATs | `intranat-` | `vpc` |
| CCN (Cloud Connect Network) | CCN Instances | `ccn-` | `vpc` |
| TKE (Kubernetes Engine) | Clusters | `cls-` | `tke` |
| Auto Scaling | Scaling Groups | `asg-` | `as` |
| Auto Scaling | Launch Configs | `asc-` | `as` |
| Lighthouse | Instances | `lhins-` | `lighthouse` |
| Lighthouse | Snapshots | `lhsnap-` | `lighthouse` |

## Enforced Tags

The enforcer applies the **same base tag set** as the tagger function. Tags are only added when the key is missing — existing values are **never overwritten**.

### Base Tags (all resources)

| Tag Key | Default Value | Description |
|---------|---------------|-------------|
| `TaggerOwner` | *(from resource metadata)* | Resource owner (CreatedBy or "unknown") |
| `TaggerCreated` | *(from resource metadata)* | Creation timestamp (CreatedTime) |
| `TaggerCanDelete` | `YES` | Safe to delete flag |
| `TaggerTTL` | `3` | Time-to-live (days) |
| `TaggerProject` | `n/a` | Project designation |

### Service-Specific Extra Tags

| Service | Extra Tag Keys | Description |
|---------|---------------|-------------|
| CVM, Lighthouse | `TaggerAutoOff`, `TaggerAutoStart` | Power management |
| CBS | `TaggerUsage`, `TaggerLinkedCVM` | Disk metadata |
| CBS Snapshot | `TaggerSourceDisk`, `TaggerDiskUsage` | Source disk info |
| EIP | `TaggerType`, `TaggerLinkedResource` | EIP type & binding |
| ENI | `TaggerLinkedResource` | Bound CVM instance |
| HAVIP | `TaggerSubnet`, `TaggerVpc` | Network placement |
| CCN | `TaggerCcnName` | CCN instance name |
| Lighthouse Snapshot | `TaggerSourceInstance` | Source instance |

## Prerequisites

- Tencent Cloud account with SCF service enabled
- SCF execution role with required IAM permissions
- Python 3.9+ runtime

## Installation

### 1. Clone Repository

```bash
git clone https://github.com/tudorpaultoma/tc-tag-enforcer.git
cd tc-tag-enforcer
```

### 2. Build Deployment Package

```bash
chmod +x deploy.sh
./deploy.sh
```

### 3. Deploy to SCF

| Setting | Value |
|---------|-------|
| Runtime | Python 3.9 |
| Handler | `index.main_handler` |
| Memory | 512 MB |
| Timeout | 300 seconds |
| Trigger | Timer (cron) |

### 4. Configure Environment Variables

| Variable | Required | Description | Example |
|----------|----------|-------------|---------|
| `ENFORCE_REGIONS` | No | Comma-separated regions to scan (defaults to all 16 regions) | `eu-frankfurt,ap-singapore` |
| `DEFAULT_TAGS` | No | JSON override for default tags | `{"TaggerTTL":"7"}` |
| `ENFORCE_SERVICES` | No | Comma-separated service filter | `cvm,clb,cbs` |

### 5. Configure Timer Trigger

Recommended cron expressions:

| Schedule | Cron Expression |
|----------|----------------|
| Every 6 hours | `0 0 */6 * * * *` |
| Every 12 hours | `0 0 */12 * * * *` |
| Daily at midnight | `0 0 0 * * * *` |
| Weekdays at 9 AM | `0 0 9 * * MON-FRI *` |

### 6. Attach IAM Policy

Create a custom CAM policy using the template in `policies/enforcer-policy.json` and attach it to the SCF execution role.

See [DEPLOYMENT.md](DEPLOYMENT.md) for detailed step-by-step instructions.

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Timer Trigger                        │
│              (e.g. every 6 hours)                       │
└─────────────────────┬───────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────┐
│                 SCF Tag Enforcer                        │
│                  (index.py)                             │
│                                                         │
│  For each region in ENFORCE_REGIONS:                    │
│    For each service in scope:                           │
│      1. List all resources (paginated)                  │
│      2. Check existing tags on each resource            │
│      3. Compute missing tag keys                        │
│      4. Apply only missing keys via TagResources API    │
└─────────────────────────────────────────────────────────┘
                      │
           ┌──────────┼──────────┐
           ▼          ▼          ▼
     ┌──────────┐ ┌────────┐ ┌────────┐
     │ CVM API  │ │ VPC API│ │ Tag API│  ... (all service APIs)
     └──────────┘ └────────┘ └────────┘
```

## Relationship with tc-tagger-function

| Aspect | tc-tagger-function | tc-tag-enforcer |
|--------|-------------------|-----------------|
| Trigger | COS (CloudAudit events) | Timer (scheduled) |
| Scope | Newly created resources | ALL existing resources |
| Tag Source | Extracted from event context | Default values |
| Overwrite | No (first tag wins) | No (never overwrites) |
| Purpose | Tag at creation time | Enforce compliance |

**Together** they form a complete tagging solution:
1. **Tagger** catches new resources instantly with rich context (owner, creation date)
2. **Enforcer** runs periodically to catch anything missed and ensure compliance

## Configuration

### Custom Default Tags

Override the default tag values via the `DEFAULT_TAGS` environment variable:

```json
{
  "TaggerCanDelete": "NO",
  "TaggerTTL": "30",
  "TaggerProject": "production"
}
```

### Service Filtering

To enforce tags on specific services only, set `ENFORCE_SERVICES`:

```
ENFORCE_SERVICES=cvm,clb,cbs,eip
```

Available service keys: `cvm`, `clb`, `cbs`, `snapshot`, `eip`, `eni`, `havip`, `nat`, `ccn`, `tke`, `asg`, `lc`, `lighthouse`, `lighthouse_snapshot`

## Troubleshooting

### No tags applied

1. Check `ENFORCE_REGIONS` is set correctly
2. Verify the execution role has the required IAM permissions
3. Check SCF function logs for error messages

### Permission errors

Ensure the execution role includes `policies/enforcer-policy.json` permissions. The role must have trust entity `scf.tencentcloudapi.com`.

### Function timeout

For accounts with many resources, increase the timeout (max 900s) or reduce the region/service scope.

## Project Structure

```
tc-tag-enforcer/
├── policies/
│   └── enforcer-policy.json    # CAM policy template
├── services/
│   ├── __init__.py
│   ├── autoscaling.py          # AS group + launch config enforcement
│   ├── cbs.py                  # CBS disk enforcement
│   ├── ccn.py                  # CCN enforcement
│   ├── clb.py                  # CLB enforcement
│   ├── cvm.py                  # CVM instance enforcement
│   ├── eip.py                  # EIP enforcement
│   ├── eni.py                  # ENI enforcement
│   ├── havip.py                # HAVIP enforcement
│   ├── lighthouse.py           # Lighthouse instance + snapshot enforcement
│   ├── nat.py                  # NAT Gateway (public + private) enforcement
│   ├── snapshot.py             # CBS snapshot enforcement
│   └── tke.py                  # TKE cluster enforcement
├── .gitignore
├── CHANGELOG.md
├── DEPLOYMENT.md
├── LICENSE
├── README.md
├── deploy.sh                   # Deployment package builder
├── index.py                    # Main SCF handler + shared utilities
└── requirements.txt            # Python dependencies
```

## Security

- **Least privilege**: The IAM policy grants only Describe (read) and TagResources (write tags) permissions
- **No secrets in code**: Credentials are injected via SCF execution role environment variables
- **Read at call time**: Credentials are read during invocation, not at module import time
- **No data modification**: The enforcer only adds tags — it never modifies, deletes, or creates resources

## License

This project is licensed under the GNU General Public License v3.0 — see the [LICENSE](LICENSE) file for details.

## Author

Tudor Toma
