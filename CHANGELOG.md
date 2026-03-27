# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
