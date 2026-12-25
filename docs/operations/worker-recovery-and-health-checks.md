# Worker Recovery and Health Checks

## 1. Overview

This document records the investigation, recovery, and post-recovery validation of the two EC2 instances running Cribl Edge workers in the AWS DataOps Observability Pipeline project.

The purpose is to:
- Document the symptoms and investigation findings.
- Record the recovery actions performed.
- Verify worker health and log-delivery functionality after recovery.
- Establish operational recommendations for future incidents.

The investigation identified intermittent Systems Manager (SSM) session instability and periods of high resource utilization. Rebooting the workers restored normal access and service operation. However, the investigation did not establish a definitive root cause.

## 2. Worker Infrastructure

Both workers run Amazon Linux 2023 and Cribl Edge in managed-edge mode.

| Property | Worker 1 | Worker 2 |
|---|---|---|
| Instance ID | i-072d4c6f13afdb83e | i-03192a28343414747 |
| Private IP | 10.0.2.212 | 10.0.3.124 |
| Instance type | t3.micro | t3.micro |
| Operating system | Amazon Linux 2023 | Amazon Linux 2023 |
| Cribl Edge version | 4.21.0-5bbb9984 | 4.21.0-5bbb9984 |
| Operating mode | managed-edge | managed-edge |

Both instances use the project worker IAM role and are managed through AWS Systems Manager.

## 3. Incident Symptoms

The investigation followed reports of intermittent access and operational issues affecting the worker instances.

The observed symptoms included:

- SSM sessions becoming unresponsive or disconnecting.
- Periods of high memory utilization and low available memory.
- Elevated system load and disk I/O activity in historical monitoring observations.
- Delays or apparent hangs when running some Cribl CLI commands.

These symptoms were not consistently present. Their occurrence suggested that the worker instances required further health checks and investigation.

**Important:** The available evidence did not establish a single root cause. Resource pressure, SSM connectivity, and Cribl CLI behavior were investigated as separate areas rather than assumed to share one cause.

## 4. Investigation

### 4.1 Systems Manager (SSM)

SSM connectivity was checked on both worker instances.

The investigation found that:
- Both instances were configured with the project worker IAM role.
- The instances experienced intermittent SSM session instability.
- Rebooting the instances restored access through SSM.

The available evidence does not establish whether the SSM instability originated from operating-system resource pressure, connectivity issues, or another underlying cause.

### 4.2 Operating-System Resource Utilization

Resource utilization was reviewed using system-level commands and monitoring observations.

Historical observations included:
- High memory utilization and periods of very low available RAM.
- Elevated system load.
- High disk I/O activity and I/O wait.
- No confirmed out-of-memory (OOM) event or swap activity in the reviewed observations.

These findings indicate that resource pressure was a concern, particularly on the smaller worker instances. However, they do not independently establish the cause of the SSM or CLI issues.

### 4.3 Cribl Edge Service

Cribl Edge was checked on both workers.

The following were confirmed:
- Cribl Edge was installed and running.
- Both workers operated in managed-edge mode.
- Both workers were connected to the Cribl Cloud leader.
- The installed version was 4.21.0-5bbb9984.

The investigation also compared Cribl CLI behavior when commands were executed as root and as the dedicated `cribl` user.

The status command must be executed using the account that owns the Cribl installation. Running it as root produced an ownership error. Running it as the `cribl` user returned the expected service status.

The recommended commands are:

```bash
sudo -u cribl /opt/cribl/bin/cribl status
sudo -u cribl /opt/cribl/bin/cribl version
```

## 5. Recovery Actions

The recovery process focused on restoring worker availability and confirming that the services were operating normally.

The following actions were performed:

1. Rebooted the affected EC2 worker instances.
2. Re-established access through AWS Systems Manager.
3. Checked the Cribl Edge service status on both instances.
4. Reviewed operating-system resource utilization after recovery.
5. Generated test log events to validate the end-to-end log delivery path.

The reboots restored SSM access and normal worker operation. They should be considered recovery actions rather than a permanent solution, since the underlying cause of the earlier instability was not established.

## 6. Post-Recovery Validation

### 6.1 Service Health

After recovery, Cribl Edge was confirmed to be active on both workers.

The CLI status checks returned:

- Status: Up
- Mode: managed-edge
- Software version: 4.21.0-5bbb9984
- Master: main-beloved-noether-127yaen.cribl.cloud:4200

### 6.2 Resource Utilization

Post-recovery checks showed improved resource availability.

| Metric | Worker 1 | Worker 2 |
|---|---:|---:|
| Total RAM | 916 MiB | 916 MiB |
| Used RAM | 488 MiB | 479 MiB |
| Available RAM | 286 MiB | 298 MiB |
| Swap | 0 | 0 |
| Root disk usage | 30% | 29% |
| Root disk available | 5.6 GB | 5.7 GB |

These measurements represent point-in-time observations after recovery. They indicate improved resource headroom but do not guarantee that resource pressure will not recur.

### 6.3 End-to-End Log Delivery

Test log events were generated on both workers and checked in Cribl Cloud Live Data.

The following test events were observed:

- Worker 1: `CRIBL_E2E_TEST_WORKER1_AFTER_REBOOT_20261223`
- Worker 2: `CRIBL_E2E_TEST_WORKER2_HEALTH_CHECK_20261223`

The events appeared with the expected worker hostnames and project metadata.

The observed metadata included:

- Project: `aws-dataops-observability-pipeline`
- Environment: `dev`
- Data source: `systemd-journal`
- Platform: `aws`
- Service: `ec2`
- Pipeline: `aws_dataops_journal_processing`

This confirmed that journal collection, pipeline processing and enrichment, and delivery to Cribl Cloud were functioning during the tests.

## 7. Monitoring and Alerting

Prometheus was configured to monitor the worker instances through Node Exporter metrics.

The Prometheus alert rules include:

| Alert | Condition | Severity |
|---|---|---|
| HighCPUUsage | CPU utilization above 80% for 5 minutes | Warning |
| HighMemoryUsage | Memory utilization above 85% for 5 minutes | Warning |
| LowDiskSpace | Root disk available space below 15% for 5 minutes | Critical |
| MonitoringTargetDown | Monitoring target unavailable for 2 minutes | Critical |
| Worker2MemoryWarning | Worker 2 available memory below 20% for 5 minutes | Warning |
| Worker2MemoryCritical | Worker 2 available memory below 10% for 2 minutes | Critical |
| Worker2DiskWarning | Worker 2 root disk available space below 20% for 5 minutes | Warning |
| Worker2DiskCritical | Worker 2 root disk available space below 10% for 2 minutes | Critical |

Email notification delivery was also tested successfully through the configured alerting setup.

Following recovery, the Prometheus-managed alerts were inactive during the reviewed checks, indicating that their triggering conditions were no longer being met at that time.

### Monitoring Considerations

- Review alert thresholds periodically as workload and resource requirements change.
- Review overlapping general and Worker 2-specific memory and disk alert rules to avoid redundant notifications.
- Consider introducing worker-specific thresholds for Worker 1 if monitoring observations justify them.
- Continue monitoring available memory, disk space, CPU utilization, and worker availability.

## 8. Operational Recommendations

Based on the investigation and recovery results, the following practices are recommended:

1. **Monitor before restarting:** Review system resource utilization and service status before deciding to reboot a worker.
2. **Use the correct Cribl account:** Run Cribl CLI commands as the `cribl` user to avoid ownership-related errors.
3. **Validate after recovery:** Confirm SSM access, Cribl Edge service health, resource availability, and log delivery after any recovery action.
4. **Investigate recurring issues:** If resource pressure or SSM instability returns, collect system logs and monitoring data before taking further recovery actions.
5. **Avoid routine reboots as a preventive measure:** Scheduled reboots do not address the underlying cause of resource pressure or connectivity instability.
6. **Review monitoring coverage:** Ensure both workers have appropriate alert thresholds and that notifications are functioning.

## 9. Lessons Learned

The investigation highlighted several operational lessons:

- Infrastructure availability should be assessed alongside application and service health.
- A successful service status check does not, by itself, confirm end-to-end data delivery.
- End-to-end test events provide useful evidence that collection, processing, and delivery are functioning.
- Rebooting can restore service availability, but it should not replace root-cause investigation.
- Running administrative tools under their intended service accounts helps avoid permission and ownership issues.
- Monitoring should provide enough historical data to help identify recurring resource-pressure patterns.

## 10. Outstanding Items

The following items remain relevant for future operational improvements:

- Investigate the underlying cause if SSM instability or high resource utilization recurs.
- Review overlapping Prometheus alert thresholds.
- Evaluate whether Worker 1 requires additional worker-specific alert rules.
- Continue observing worker resource utilization over time to establish normal operating baselines.

## 11. Recovery Outcome

Both EC2 workers were successfully recovered and validated.

At the time of the post-recovery checks:

- SSM access was restored.
- Cribl Edge was active on both workers.
- Resource availability had improved.
- Test journal events from both workers were visible in Cribl Cloud Live Data.
- The expected project and pipeline metadata was present.

The recovery was successful, but the original cause of the intermittent instability remains undetermined. Continued monitoring and investigation of any recurrence are therefore recommended.
