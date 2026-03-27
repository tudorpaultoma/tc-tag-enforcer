# Deployment Guide

Step-by-step instructions for deploying the SCF Tag Enforcer to Tencent Cloud.

## Prerequisites

- Tencent Cloud account with SCF service enabled
- Python 3.9+ installed locally (for building the deployment package)
- `pip3` available in your PATH

## Step 1: Build Deployment Package

```bash
git clone https://github.com/tudorpaultoma/tc-tag-enforcer.git
cd tc-tag-enforcer
chmod +x deploy.sh
./deploy.sh
```

This creates `scf-tag-enforcer.zip` containing all code and dependencies.

## Step 2: Create SCF Execution Role

### 2.1 Create CAM Role

1. Navigate to **CAM Console** → **Roles** → **Create Role**
2. Select **Tencent Cloud Service** as the role entity
3. Select **SCF (Serverless Cloud Function)** as the service
4. Name the role: `SCF_TagEnforcer_Role`

### 2.2 Attach Policy

1. Navigate to **CAM Console** → **Policies** → **Create Custom Policy** → **Create by Policy Syntax**
2. Select **Blank Template**
3. Paste the contents of `policies/enforcer-policy.json`
4. Name the policy: `TagEnforcerPolicy`
5. Attach this policy to the `SCF_TagEnforcer_Role` role

### Policy Summary

The policy grants:

| Permission | Purpose |
|-----------|---------|
| `tag:TagResources` | Apply tags to resources |
| `tag:DescribeResourceTagsByResourceIds*` | Read existing tags |
| `cvm:DescribeInstances` | List CVM instances |
| `vpc:Describe*` | List EIPs, ENIs, HAVIPs, NATs, CCNs |
| `clb:DescribeLoadBalancers` | List CLB instances |
| `cbs:DescribeDisks`, `cbs:DescribeSnapshots` | List CBS disks and snapshots |
| `tke:DescribeClusters` | List TKE clusters |
| `as:Describe*` | List Auto Scaling resources |
| `lighthouse:Describe*` | List Lighthouse resources |

## Step 3: Create SCF Function

1. Navigate to **SCF Console** → **Functions** → **Create**
2. Configure:

| Setting | Value |
|---------|-------|
| Function Name | `tag-enforcer` |
| Region | Any (function scans remote regions via API) |
| Runtime | Python 3.9 |
| Creation Method | Upload ZIP |
| Upload | Select `scf-tag-enforcer.zip` |
| Handler | `index.main_handler` |
| Memory | 512 MB |
| Timeout | 300 seconds (increase for large accounts) |
| Execution Role | `SCF_TagEnforcer_Role` |

## Step 4: Configure Environment Variables

In the SCF function configuration, add:

| Variable | Value | Notes |
|----------|-------|-------|
| `ENFORCE_REGIONS` | `eu-frankfurt,ap-singapore` | Optional — defaults to all 16 regions below |
| `DEFAULT_TAGS` | `{}` | Optional — JSON object to override defaults |
| `ENFORCE_SERVICES` | | Optional — comma-separated service filter |

**Note**: If `ENFORCE_REGIONS` is not set, the enforcer will scan all major Tencent Cloud regions by default (see list below). This may increase execution time and cost for large accounts.

### Available Regions (Tencent Cloud International)

```
ap-bangkok, ap-beijing, ap-chengdu, ap-chongqing, ap-guangzhou,
ap-hongkong, ap-jakarta, ap-nanjing, ap-seoul,
ap-shanghai, ap-singapore, ap-tokyo, eu-frankfurt,
na-ashburn, na-siliconvalley, sa-saopaulo
```

## Step 5: Configure Timer Trigger

1. In the SCF function → **Trigger Management** → **Create Trigger**
2. Configure:

| Setting | Value |
|---------|-------|
| Trigger Type | Timer |
| Timer Name | `enforcer-schedule` |
| Trigger Cycle | Custom |
| Cron Expression | `0 0 */6 * * * *` (every 6 hours) |
| Enable | Yes |

### Recommended Schedules

| Use Case | Cron Expression | Description |
|----------|----------------|-------------|
| Standard | `0 0 */6 * * * *` | Every 6 hours |
| Light | `0 0 0 * * * *` | Daily at midnight |
| Aggressive | `0 0 * * * * *` | Every hour |
| Business hours | `0 0 9,12,18 * * MON-FRI *` | 3x/day weekdays |

## Step 6: Verify

1. **Manual test**: Click **Test** in the SCF console with an empty event `{}`
2. **Check logs**: Review the function execution logs for scan results
3. **Verify tags**: Check a few resources in the console to confirm tags were applied

### Expected Log Output

```json
{"step": "enforcer_start", "regions": ["eu-frankfurt"], "default_tags": {...}}
{"step": "enforce_cvm", "region": "eu-frankfurt", "scanned": 12, "enforced": 3}
{"success": "cvm_enforced", "instance_id": "ins-xxx", "tags_added": 2, "keys_added": ["TaggerTTL", "TaggerProject"]}
{"step": "enforcer_complete", "summary": {"total_scanned": 87, "total_enforced": 15}}
```

## Updating

To update the function code:

1. Rebuild: `./deploy.sh`
2. Upload the new `scf-tag-enforcer.zip` via SCF Console → **Function Code** → **Upload ZIP**
3. Or use the Tencent Cloud CLI:

```bash
tccli scf UpdateFunctionCode \
  --FunctionName tag-enforcer \
  --ZipFile $(base64 scf-tag-enforcer.zip)
```
