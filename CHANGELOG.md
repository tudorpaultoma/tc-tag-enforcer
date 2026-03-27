# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.1] - 2026-03-27

### Fixed

- **Lighthouse `UnsupportedRegion`**: `ap-chongqing` is not supported by Lighthouse API — now skipped silently instead of logging errors

### Removed

- **One-time correction module** (`services/correction.py`): No longer needed after successful run — removed `ENFORCE_CORRECT` env var support

## [1.2.0] - 2026-03-27

### Fixed

- **Removed unsupported regions**: `eu-moscow`, `na-toronto`, `ap-mumbai` removed from default list (all returned UnsupportedRegion errors)
- **CCN now global**: CCN instances are scanned once (first region) instead of duplicated across every region — was scanning 3 CCNs × 19 regions = 57 wasted API calls
- **TaggerOwner/TaggerCreated now use real values**: Extracted from resource metadata (e.g. `CreatedTime`, `CreatedBy`) instead of placeholder `enforcer`/`enforced` strings

### Added

- `GLOBAL_SERVICES` config — services like CCN that are global are scanned once

### Changed

- Default regions reduced from 19 to 16 (removed unsupported ones)
- `DEFAULT_TAGS` no longer includes `TaggerOwner`/`TaggerCreated` — these are computed per-resource

### Default Regions (updated)

```
ap-bangkok, ap-beijing, ap-chengdu, ap-chongqing, ap-guangzhou,
ap-hongkong, ap-jakarta, ap-nanjing, ap-seoul,
ap-shanghai, ap-singapore, ap-tokyo, eu-frankfurt,
na-ashburn, na-siliconvalley, sa-saopaulo
```

## [1.1.0] - 2026-03-27

### Changed

- **ENFORCE_REGIONS now optional**: Defaults to all major Tencent Cloud regions (19 regions) if not specified
- Environment variable configuration simplified — all variables now optional

### Fixed

- **CAM Policy corrections**: Removed non-existent API actions
  - `cbs:DescribeDisks` → moved to `cvm:DescribeDisks`
  - `cbs:DescribeSnapshots` → already existed as `cvm:DescribeSnapshots`
  - Removed `tag:DescribeResourceTagsByResourceIdsEx` (not available)

### Default Regions

When `ENFORCE_REGIONS` is not set, the enforcer scans:
```
ap-bangkok, ap-beijing, ap-chengdu, ap-chongqing, ap-guangzhou,
ap-hongkong, ap-jakarta, ap-mumbai, ap-nanjing, ap-seoul,
ap-shanghai, ap-singapore, ap-tokyo, eu-frankfurt, eu-moscow,
na-ashburn, na-siliconvalley, na-toronto, sa-saopaulo
```

## [1.0.0] - 2026-03-27

### Added

- **Initial Release**: Scheduled tag enforcement for all services in scope of tc-tagger-function
- **CVM Instance Enforcement**: Scans all CVM instances, enforces base tags + `TaggerAutoOff`/`TaggerAutoStart`
- **CLB Enforcement**: Scans all Cloud Load Balancers, enforces base tags
- **CBS Disk Enforcement**: Scans all CBS disks, enforces base tags + `TaggerUsage`/`TaggerLinkedCVM`
- **CBS Snapshot Enforcement**: Scans all CBS snapshots, enforces base tags + `TaggerSourceDisk`/`TaggerDiskUsage`
- **EIP Enforcement**: Scans all Elastic IPs, enforces base tags + `TaggerType`/`TaggerLinkedResource`
- **ENI Enforcement**: Scans all Elastic Network Interfaces, enforces base tags + `TaggerLinkedResource`
- **HAVIP Enforcement**: Scans all High-Availability Virtual IPs, enforces base tags + `TaggerSubnet`/`TaggerVpc`
- **NAT Gateway Enforcement**: Scans all public NAT (`nat-xxx`) and private NAT (`intranat-xxx`) gateways
- **CCN Enforcement**: Scans all Cloud Connect Network instances, enforces base tags + `TaggerCcnName`
- **TKE Cluster Enforcement**: Scans all Tencent Kubernetes Engine clusters
- **Auto Scaling Enforcement**: Scans all scaling groups (`asg-xxx`) and launch configurations (`asc-xxx`)
- **Lighthouse Instance Enforcement**: Scans all Lighthouse instances, enforces base tags + power management tags
- **Lighthouse Snapshot Enforcement**: Scans all Lighthouse snapshots, enforces base tags + `TaggerSourceInstance`
- **Non-Destructive Policy**: Existing tag keys are **never overwritten**; only missing keys are added
- **Configurable Defaults**: Override default tag values via `DEFAULT_TAGS` environment variable (JSON)
- **Service Filtering**: Optionally enforce only specific services via `ENFORCE_SERVICES`
- **Multi-Region Support**: Scan multiple regions in a single invocation via `ENFORCE_REGIONS`
- **CAM Policy Template**: `policies/enforcer-policy.json` with least-privilege permissions
- **Deployment Script**: `deploy.sh` builds SCF-ready ZIP package
- **Comprehensive Documentation**: README, DEPLOYMENT guide, and CHANGELOG

### IAM Requirements

New custom policy required: `policies/enforcer-policy.json`

Permissions include:
- `tag:TagResources`, `tag:DescribeResourceTagsByResourceIds`, `tag:DescribeResourceTagsByResourceIdsEx`
- `cvm:DescribeInstances`, `cvm:DescribeSnapshots`, `cvm:DescribeAddresses`
- `vpc:DescribeAddresses`, `vpc:DescribeNatGateways`, `vpc:DescribePrivateNatGateways`, `vpc:DescribeCcns`, `vpc:DescribeNetworkInterfaces`, `vpc:DescribeHaVips`
- `clb:DescribeLoadBalancers`
- `cbs:DescribeDisks`, `cbs:DescribeSnapshots`
- `tke:DescribeClusters`
- `as:DescribeAutoScalingGroups`, `as:DescribeLaunchConfigurations`
- `lighthouse:DescribeInstances`, `lighthouse:DescribeSnapshots`
