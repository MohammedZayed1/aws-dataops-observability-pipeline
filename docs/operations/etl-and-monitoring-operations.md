# ETL and Monitoring Operations

## 1. Overview

This document describes the operational setup and validation procedures for the Python ETL workflow and the project's monitoring infrastructure.

It complements the [Worker Recovery and Health Checks](worker-recovery-and-health-checks.md) guide, which covers Cribl Edge worker recovery.

The project currently uses:
- Amazon S3 for raw and curated data storage.
- A Python ETL application running on a dedicated EC2 instance.
- systemd for ETL service management and scheduling configuration.
- Amazon Athena for querying curated Parquet data.
- Prometheus, Grafana, and Alertmanager for infrastructure monitoring and alerting.

## 2. Python ETL Infrastructure

The Python ETL application runs on a dedicated Amazon Linux 2023 EC2 instance.

The application is installed at:

`/opt/dataops/etl/`

Its Python virtual environment is:

`/opt/dataops/etl-venv/`

### 2.1 ETL Configuration

| Variable | Value |
|---|---|
| AWS_REGION | eu-central-1 |
| S3_BUCKET_NAME | Project data lake bucket |
| RAW_PREFIX | logs/ |
| CURATED_PREFIX | curated/ |
| PYTHONPATH | /opt/dataops/etl/src |

The EC2 instance accesses AWS services through its attached IAM instance profile. AWS credentials should not be embedded in the application configuration.

### 2.2 systemd Service

The ETL application is managed by `dataops-etl.service`.

The service executes the application in write mode and uses `flock` to prevent overlapping executions.

Inspect the service:

```bash
sudo systemctl status dataops-etl.service
```

Inspect recent execution logs:

```bash
sudo journalctl -u dataops-etl.service -n 100 --no-pager
```

Run the service manually:

```bash
sudo systemctl start dataops-etl.service
```

Check the latest execution result:

```bash
sudo systemctl show dataops-etl.service \
  -p Result \
  -p ExecMainStatus \
  -p ActiveState
```

A successful execution should report a successful result and exit status `0`.

### 2.3 Scheduled Execution

A systemd timer named `dataops-etl.timer` is configured.

Its intended schedule is:
- Initial execution: five minutes after boot.
- Subsequent executions: every 15 minutes after the previous activation.

Inspect the timer:

```bash
sudo systemctl status dataops-etl.timer
```

List scheduled timers:

```bash
sudo systemctl list-timers --all | grep dataops-etl
```

**Current operational state:** The timer is configured but intentionally disabled. Automatic recurring ETL execution has not been activated. The service can be run manually when required.

Do not enable the timer without reviewing the operational implications and explicitly approving scheduled writes.

## 3. ETL Processing and Idempotency

The ETL application supports:
- Extracting and decompressing raw S3 objects.
- Parsing NDJSON records.
- Normalizing timestamps to UTC.
- Transforming records into a structured schema.
- Writing Snappy-compressed Parquet files partitioned by event date.

The loader checks whether the corresponding curated output already exists before writing it.

This prevents successfully processed source objects from producing duplicate curated output during subsequent runs. Existing outputs are skipped, while missing outputs can be written.

### 3.1 S3 Data Layout

Raw data:

`s3://<bucket>/logs/`

Curated data:

`s3://<bucket>/curated/year=YYYY/month=MM/day=DD/`

The curated files use Parquet format with Snappy compression.

### 3.2 Validation Results

The implemented ETL workflow was tested against the available raw S3 data.

The validation confirmed:
- 11 raw source objects were processed successfully.
- 239 events were handled.
- 11 curated Parquet objects were present.
- All 11 source objects had corresponding curated outputs.
- The curated outputs shared a consistent 22-column schema.
- The loader skipped existing outputs during the subsequent service execution.

The successful service execution completed with zero failed source objects and exit status `0`.

These results describe the tested dataset and execution period; they should not be interpreted as a guarantee about future ingestion volumes or production workloads.


## 4. Athena and Data Catalog Validation

Amazon Athena was configured to query the curated Parquet data using the AWS Glue Data Catalog.

The project uses:
- Data Catalog database: `aws_dataops_observability_pipeline_dev`
- Table: `curated_logs`
- Table location: the project's `curated/` S3 prefix
- Query engine: Athena Engine 3
- Partition columns: `year`, `month`, and `day`

Partition discovery was performed using:

```sql
MSCK REPAIR TABLE curated_logs;
```

The validation discovered four date partitions containing 239 records in total.

Queries were successfully executed to inspect daily event distribution, severity distribution, host and application distribution, and selected test events.


## 5. AWS Glue Limitation

The repository contains a separate PySpark transformation script:

`glue/scripts/transform_logs.py`

Terraform also manages Glue-related supporting resources, including the Data Catalog database, IAM configuration, and script upload.

However, AWS Glue job creation was blocked by an AWS account-level restriction, despite the IAM permissions assigned to the project identity.

A conditional Terraform feature flag was introduced:

```hcl
variable "enable_glue_job" {
  description = "Whether to create the AWS Glue ETL job"
  type        = bool
  default     = false
}
```

The Glue job resource is controlled by this variable and is disabled by default.

The current Terraform plan reports no infrastructure changes with the default configuration.

**Important:** The Glue transformation job has not been successfully created or executed. The working Python ETL application and Athena queries provide the validated processing and analytics path at this stage.

Reassess Glue job provisioning only after the AWS account restriction is resolved.


## 6. Monitoring Infrastructure

The monitoring stack runs on a dedicated Ubuntu EC2 instance and uses Docker containers.

The stack includes:
- Prometheus.
- Grafana.
- Alertmanager.
- Node Exporter.
- NGINX Prometheus Exporter.
- The project application.

### 6.1 Accessing Grafana

The monitoring instance can be accessed through AWS Systems Manager port forwarding.

From a local terminal with AWS CLI configured, run:

```bash
aws ssm start-session \
  --target i-068d2b91a598e1e1c \
  --document-name AWS-StartPortForwardingSession \
  --parameters '{"portNumber":["3000"],"localPortNumber":["3000"]}' \
  --region eu-central-1
```

Keep the session open and access Grafana at:

`http://localhost:3000`

This approach avoids requiring a public inbound Grafana port.

### 6.2 Container Health

List running containers:

```bash
docker ps
```

Inspect a specific container:

```bash
docker inspect <container_name>
```

Review container logs:

```bash
docker logs --tail 100 <container_name>
```

### 6.3 Prometheus Targets

Prometheus is configured to scrape six targets:

| Target | Purpose |
|---|---|
| localhost:9090 | Prometheus metrics |
| node-exporter:9100 | Monitoring instance metrics |
| 10.0.1.40:9100 | ETL EC2 metrics |
| 10.0.2.212:9100 | Worker 1 metrics |
| 10.0.3.124:9100 | Worker 2 metrics |
| nginx-exporter:9113 | NGINX metrics |

The targets were verified as healthy (`UP`) during the latest monitoring validation.

### 6.4 Alerting

Prometheus currently has eight configured alert rules covering:
- High CPU utilization.
- High memory utilization.
- Low disk space.
- Monitoring target availability.
- Worker 2 memory warning and critical thresholds.
- Worker 2 disk warning and critical thresholds.

Alertmanager handles email notifications through the configured Gmail SMTP integration.

Email notification delivery was tested successfully.

The alert rules were healthy during the latest validation. Their active state depends on the monitored conditions at any given time.

Sensitive SMTP credentials must remain outside the repository.


## 7. Operational Checks

| Component | Check |
|---|---|
| ETL service | `sudo systemctl status dataops-etl.service` |
| ETL timer | `sudo systemctl status dataops-etl.timer` |
| ETL logs | `sudo journalctl -u dataops-etl.service -n 100 --no-pager` |
| Docker containers | `docker ps` |
| Prometheus targets | Review target health in the Prometheus UI |
| Grafana | Check the Grafana health endpoint |
| Alertmanager | Check the Alertmanager health endpoint |
| Curated data | Query `curated_logs` in Athena |

When troubleshooting, inspect service logs and monitoring data before restarting services or instances.

## 8. Known Limitations and Future Work

The following items remain relevant:
- The ETL timer has not been enabled for recurring execution.
- Operational monitoring can be expanded to include ETL-specific success, failure, and processing-volume metrics.
- Additional automated data-quality and integration tests can strengthen pipeline validation.
- AWS Glue job provisioning remains subject to the account-level restriction.
- Alert thresholds and worker-specific rules should be reviewed as workload baselines evolve.
- Recovery and failure-handling procedures should be tested as the pipeline develops.

## 9. Operational Status

At the time of the latest validation:
- The Python ETL application was installed on its dedicated EC2 instance.
- The systemd service completed a successful execution.
- The scheduled timer was configured but disabled.
- Curated Parquet data was available in S3.
- Athena successfully queried the curated dataset.
- Prometheus targets were healthy.
- Grafana and Alertmanager health checks succeeded.
- Email notification delivery was tested successfully.
- The AWS Glue job remained uncreated due to the account-level restriction.
