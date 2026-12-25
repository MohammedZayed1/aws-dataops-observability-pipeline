# AWS DataOps & Observability Pipeline

An end-to-end DevOps, DataOps, and observability project built on AWS. The project combines infrastructure as code, containerized application deployment, centralized log ingestion, cloud-based data storage, log transformation, and infrastructure monitoring.

The platform demonstrates how application delivery and infrastructure monitoring can coexist with a cloud-native log ingestion and data processing architecture.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Architecture](#architecture)
- [Technology Stack](#technology-stack)
- [AWS Infrastructure](#aws-infrastructure)
- [Application Deployment](#application-deployment)
- [Data Ingestion Pipeline](#data-ingestion-pipeline)
- [Data Lake and Processing](#data-lake-and-processing)
- [Monitoring and Observability](#monitoring-and-observability)
- [Alerting and Notifications](#alerting-and-notifications)
- [CI/CD Pipeline](#cicd-pipeline)
- [Testing and Verification](#testing-and-verification)
- [Worker Recovery and Operations](#worker-recovery-and-operations)
- [Repository Structure](#repository-structure)
- [Prerequisites](#prerequisites)
- [Deployment Guide](#deployment-guide)
- [Security Practices](#security-practices)
- [Known Limitations and Future Improvements](#known-limitations-and-future-improvements)
- [Documentation](#documentation)
- [Author](#author)

---

## Project Overview

The **AWS DataOps & Observability Pipeline** is a practical cloud engineering project designed to demonstrate the integration of DevOps, DataOps, and observability practices using AWS services and open-source tools.

The project consists of two complementary technical paths.

### 1. Application Deployment and Infrastructure Monitoring

This path demonstrates:

- Infrastructure provisioning using Terraform.
- Containerized application deployment using Docker and Docker Compose.
- CI/CD automation using GitHub Actions.
- Container image management through Amazon ECR.
- Secure GitHub-to-AWS authentication using OpenID Connect (OIDC).
- Infrastructure and application monitoring using Prometheus and Grafana.
- Alerting and notifications using Alertmanager.
- Monitoring configuration deployment with backup and rollback safeguards.

### 2. Centralized Log Ingestion and Data Processing

This path demonstrates:

- System log collection from multiple AWS EC2 workers using Cribl Edge.
- Log processing and enrichment through Cribl Stream.
- Delivery of log events to Amazon Kinesis Data Streams.
- Data delivery to Amazon S3 through Amazon Data Firehose.
- S3-based raw data storage.
- Log transformation using Python and PyArrow.
- An alternative PySpark transformation implementation using AWS Glue.
- Partitioned Parquet output for downstream analytics.

Together, these components provide a foundation for an AWS-based observability and data engineering platform.

---

## Architecture

The project contains two connected but distinct architectural paths.

### 1. Application Deployment and Monitoring Architecture

```text
                 Developer
                     |
                     v
               GitHub Repository
                     |
                     v
               GitHub Actions
                     |
             OIDC Authentication
                     |
                     v
                AWS Services
                     |
          +----------+----------+
          |                     |
          v                     v
      Amazon ECR             AWS SSM
          |                     |
          +----------+----------+
                     |
                     v
                 EC2 Host
                     |
                Docker Compose
                     |
          +----------+----------+
          |                     |
          v                     v
     NGINX Application      Monitoring Stack
                                  |
                    +-------------+-------------+
                    |             |             |
                    v             v             v
                Prometheus   Node Exporter  NGINX Exporter
                    |
                    v
                 Grafana
                    |
                    v
                Alertmanager
                    |
                    v
               Email Alerts
```

### 2. Centralized Log Ingestion and Data Lake Architecture

```text
             AWS EC2 Worker 1          AWS EC2 Worker 2
                   |                         |
                   v                         v
             Cribl Edge                Cribl Edge
                   |                         |
                   +------------+------------+
                                |
                                v
                         Cribl Stream Cloud
                                |
                     Log Processing Pipeline
                                |
                                v
                      Amazon Kinesis Data Streams
                                |
                                v
                       Amazon Data Firehose
                                |
                                v
                           Amazon S3
                                |
                         Raw Log Storage
                                |
                    +-----------+-----------+
                    |                       |
                    v                       v
               Python ETL              AWS Glue
                    |                       |
                    v                       v
              Transformation          Transformation
                    |                       |
                    +-----------+-----------+
                                |
                                v
                       Curated Parquet Data
```

**Architecture notes:**

- Cribl Edge workers collect system journal events from the EC2 instances.
- Cribl Stream Cloud processes and enriches events before forwarding them to Kinesis.
- Amazon Data Firehose delivers records from Kinesis to S3.
- Python ETL and AWS Glue are separate transformation implementations. They are not currently documented as one automatically orchestrated workflow.
- The Prometheus monitoring stack monitors the configured application and infrastructure targets. It is separate from the Cribl-to-S3 ingestion path.

---

## Technology Stack

| Category | Technologies |
|---|---|
| Cloud Provider | Amazon Web Services (AWS) |
| Infrastructure as Code | Terraform |
| Compute | Amazon EC2 |
| Networking | Amazon VPC, Subnets, Internet Gateway, Route Tables |
| Containerization | Docker, Docker Compose |
| Application | NGINX |
| Container Registry | Amazon ECR |
| CI/CD | GitHub Actions |
| AWS Authentication | IAM, GitHub OIDC |
| Remote Instance Management | AWS Systems Manager (SSM) |
| Log Collection | Cribl Edge |
| Log Processing | Cribl Stream |
| Streaming | Amazon Kinesis Data Streams |
| Data Delivery | Amazon Data Firehose |
| Data Storage | Amazon S3 |
| Data Catalog | AWS Glue Data Catalog |
| Data Transformation | Python, PyArrow, PySpark |
| Data Format | Apache Parquet |
| Monitoring | Prometheus |
| Visualization | Grafana |
| Metrics Collection | Node Exporter, NGINX Prometheus Exporter |
| Alerting | Alertmanager |
| Version Control | Git, GitHub |
| Development Environment | Ubuntu 22.04 LTS |

---

## AWS Infrastructure

AWS infrastructure is provisioned and managed using Terraform.

The project uses the `eu-central-1` AWS region.

### Core Infrastructure

The Terraform configuration includes:

- Amazon VPC.
- Public and private subnets.
- Internet Gateway.
- Route tables and associations.
- EC2 security groups.
- EC2 instances.
- IAM roles and instance profiles.
- Amazon ECR repository.
- GitHub Actions IAM integration.
- GitHub OIDC identity provider.

### Cribl Edge Workers

Two EC2 instances run Cribl Edge to collect system logs.

The workers are managed through Cribl Stream Cloud and use AWS Systems Manager for remote administration.

### Data Pipeline Infrastructure

Additional Terraform resources support the data ingestion and processing architecture:

- Existing Amazon Kinesis Data Stream reference.
- Amazon Data Firehose delivery stream.
- Amazon S3 data lake bucket.
- S3 bucket versioning.
- S3 server-side encryption.
- S3 public access blocking.
- ETL EC2 instance and IAM permissions.
- AWS Glue Data Catalog database.
- Upload of the Glue transformation script to S3.

### ETL EC2 Instance

Terraform provisions an Amazon Linux 2023 EC2 instance with:

- `t3.small` instance type.
- Encrypted 20 GB gp3 root volume.
- IAM instance profile.
- AWS Systems Manager access.
- Restricted inbound security-group configuration.
- Bootstrap installation of Docker, Git, and Python 3.

The bootstrap script prepares the execution environment and creates `/opt/dataops/etl`. It does not automatically clone, install, or execute the Python ETL application.

---

## Application Deployment

The application is a containerized NGINX service deployed using Docker Compose.

### Containerization

The application uses:

- `Dockerfile` to build the application image.
- `docker-compose.yml` to define and run the application and monitoring services.
- `nginx.conf` for NGINX configuration.
- Amazon ECR to store container images.

### Deployment Workflow

The deployment process follows these general steps:

1. A code change is pushed to GitHub.
2. GitHub Actions runs the configured workflow.
3. GitHub Actions authenticates to AWS through OIDC.
4. The application image is built.
5. The image is pushed to Amazon ECR.
6. AWS Systems Manager is used to execute deployment commands on the EC2 host.
7. Docker Compose updates the running application.

The deployment workflow includes rollback considerations to support recovery from unsuccessful application deployments.

---

## Data Ingestion Pipeline

The centralized log ingestion path collects system logs from multiple EC2 workers and delivers them to Amazon S3.

### 1. Log Collection — Cribl Edge

Cribl Edge runs on two EC2 worker instances.

The workers collect system journal events and forward them to Cribl Stream Cloud.

The collection process includes metadata that helps identify the source and environment of each event.

### 2. Log Processing — Cribl Stream

Cribl Stream Cloud receives events from the Edge workers.

The configured processing pipeline is:

`aws_dataops_journal_processing`

The pipeline processes and enriches events with fields such as:

- Project.
- Environment.
- Data source.
- Platform.
- Service.
- Host and application metadata.

The processed events are forwarded to Amazon Kinesis Data Streams.

### 3. Streaming — Amazon Kinesis Data Streams

The project uses the existing Kinesis Data Stream:

`aws-dataops-journal-stream`

This stream acts as the streaming entry point for the processed log events.

Terraform references the existing stream rather than creating it.

### 4. Data Delivery — Amazon Data Firehose

Amazon Data Firehose consumes records from the Kinesis stream and delivers them to the S3 data lake.

The configured delivery stream uses:

- Kinesis Data Streams as its source.
- Amazon S3 as its destination.
- A buffering size of 5 MB.
- A buffering interval of 300 seconds.
- Date-based S3 prefixes.
- A separate error-output prefix.

The raw data prefix follows this structure:

```text
logs/
└── year=YYYY/
    └── month=MM/
        └── day=DD/
```

Delivery errors are written under:

```text
errors/
```

The current Firehose configuration uses uncompressed S3 delivery.

---

## Data Lake and Processing

Amazon S3 serves as the project's data lake.

### S3 Storage

The bucket is configured with:

- Versioning enabled.
- AES-256 server-side encryption.
- All public access blocked.

The data lake separates incoming raw records from transformed data.

```text
S3 Data Lake
│
├── logs/
│   └── year=YYYY/
│       └── month=MM/
│           └── day=DD/
│
├── curated/
│   └── year=YYYY/
│       └── month=MM/
│           └── day=DD/
│
├── errors/
│
└── scripts/
    └── transform_logs.py
```

### Python ETL Application

The Python ETL implementation is located in:

`etl/src/etl/`

It provides an S3-based transformation workflow.

#### Extract

The extractor:

- Lists objects under the configured raw S3 prefix.
- Downloads source objects.
- Decompresses gzip data.
- Parses newline-delimited JSON (NDJSON).
- Validates the expected metadata header.

#### Transform

The transformation layer normalizes log records and extracts structured fields, including:

- Event time.
- Host.
- Application name.
- Message.
- Severity.
- Facility.
- Source.
- Data source.
- Platform.
- Service.
- Project.
- Environment.
- Journald metadata.
- Cribl metadata.

Timestamps are normalized to UTC.

#### Load

The loader:

- Uses a defined PyArrow schema.
- Converts nested metadata fields into JSON strings where required.
- Adds the source S3 object key.
- Groups records by UTC event date.
- Writes Snappy-compressed Parquet files.
- Uses date-based partitions.

The output structure is:

```text
curated/
└── year=YYYY/
    └── month=MM/
        └── day=DD/
            └── part-*.parquet
```

#### Execution Modes

The Python ETL application supports two execution modes:

- **Dry-run:** The default mode. Processes source objects without writing curated files to S3.
- **Write mode:** Enables S3 output using the `--write` argument.

An optional `--max-objects` argument limits the number of source objects processed.

The Python ETL application is deployed on a dedicated Amazon Linux 2023 EC2 instance and managed through a systemd service.

The service executes the application in write mode and uses `flock` to prevent overlapping executions.

A systemd timer is configured to schedule execution every 15 minutes, with an initial delay of five minutes after boot. The timer is currently disabled intentionally; recurring automatic execution has not been activated.

Operational instructions and service management commands are documented in [ETL and Monitoring Operations](docs/operations/etl-and-monitoring-operations.md).

### AWS Glue Transformation

The project also contains a separate PySpark transformation implementation:

`glue/scripts/transform_logs.py`

The Glue script:

- Reads raw log objects from S3.
- Decompresses gzip data.
- Validates the NDJSON metadata header.
- Parses event timestamps into UTC.
- Applies a structured schema.
- Processes records in batches.
- Writes Parquet output.
- Partitions output by year, month, and day.

Terraform manages the supporting Glue resources, including the Data Catalog database, IAM configuration, and transformation script upload.

The Glue job resource is controlled by the `enable_glue_job` Terraform variable, which defaults to `false`.

AWS Glue job creation is currently blocked by an AWS account-level restriction, despite the IAM permissions assigned to the project identity. Therefore, the Glue transformation job has not been successfully created or executed.

The Python ETL application is the validated transformation path currently used by the project. Athena has been configured and successfully used to query the curated Parquet data.

Glue job provisioning can be reconsidered once the AWS account restriction is resolved.

The Glue script is a separate implementation from the Python ETL application. The two approaches are documented independently to avoid implying that they are part of a single automated execution process.

---

## Monitoring and Observability

The application and infrastructure monitoring stack uses Prometheus, Grafana, exporters, and Alertmanager.

### Prometheus

Prometheus collects metrics from the configured targets.

The scrape interval is:

`15 seconds`

The current configuration includes six scrape targets across three jobs.

| Job | Target |
|---|---|
| Prometheus | `localhost:9090` |
| Node Exporter | `node-exporter:9100` |
| Node Exporter | `10.0.1.40:9100` (ETL EC2) |
| Node Exporter | `10.0.2.212:9100` (Worker 1) |
| Node Exporter | `10.0.3.124:9100` (Worker 2) |
| NGINX Exporter | `nginx-exporter:9113` |

The ETL EC2 instance and both Cribl Edge worker instances expose host-level system metrics through Node Exporter. The monitoring instance also exposes its metrics through the containerized Node Exporter.

### Grafana

Grafana provides dashboards for visualizing collected metrics.

It supports monitoring of infrastructure and application performance through Prometheus as a data source.

### Exporters

The monitoring stack uses:

- **Node Exporter:** Collects host-level system metrics.
- **NGINX Prometheus Exporter:** Exposes NGINX metrics.
- **Prometheus:** Scrapes and stores time-series metrics.

The ETL EC2 instance is included as a Prometheus scrape target. AWS Glue is not a scrape target in the current monitoring configuration.

---

## Alerting and Notifications

Prometheus alert rules define thresholds for infrastructure and monitoring health.

The current alert configuration contains eight rules.

| Alert | Condition | Duration | Severity |
|---|---|---|---|
| HighCPUUsage | CPU usage above 80% | 5 minutes | Warning |
| HighMemoryUsage | Memory usage above 85% | 5 minutes | Warning |
| LowDiskSpace | Root filesystem available space below 15% | 5 minutes | Critical |
| MonitoringTargetDown | Monitoring target is down | 2 minutes | Critical |
| Worker2MemoryWarning | Worker 2 available memory below 20% | 5 minutes | Warning |
| Worker2MemoryCritical | Worker 2 available memory below 10% | 2 minutes | Critical |
| Worker2DiskWarning | Worker 2 root filesystem available space below 20% | 5 minutes | Warning |
| Worker2DiskCritical | Worker 2 root filesystem available space below 10% | 2 minutes | Critical |

The general memory and disk rules apply to monitored targets, while the additional memory and disk thresholds are specific to Worker 2.

### Alertmanager

Alertmanager handles alert notifications.

The project uses email notifications through Gmail SMTP configuration.

Sensitive SMTP credentials are stored locally and must not be committed to the repository.

The email notification mechanism has been tested successfully.

---

## CI/CD Pipeline

GitHub Actions automates application deployment and monitoring configuration delivery.

### Application Deployment

The GitHub Actions workflow uses different execution paths depending on the triggering event.

**Pull requests targeting `main`:**

- Build the Docker image.
- Start a temporary application container.
- Run an HTTP smoke test to verify application availability.
- Do not publish images to Amazon ECR or deploy to AWS.

**Pushes to `main`:**

- Build and test the Docker image.
- Authenticate with AWS using GitHub OIDC.
- Publish the image to Amazon ECR using the commit SHA and `latest` tags.
- Trigger remote deployment on the application EC2 instance using AWS Systems Manager.
- Verify the deployment through container health checks.

**Application rollback:**

If the new image cannot be pulled, the application fails to start, or the health check does not succeed, the deployment process attempts to restore the previously deployed image.

A successful rollback restores the previous application version but does not turn the failed GitHub Actions deployment into a successful workflow run.

### Monitoring Configuration Deployment

The project includes a separate monitoring configuration deployment job that runs after the application deployment job, on pushes to `main`.

The deployment script is:

`.github/scripts/deploy-monitoring.sh`

The script retrieves the monitoring configuration files from the exact commit being deployed and performs several safeguards:

- Validates the Docker Compose configuration.
- Validates Prometheus configuration and alert rules.
- Validates Alertmanager configuration.
- Checks the expected monitoring services and protects unrelated services and resources.
- Backs up the existing monitoring configuration before applying changes.
- Restarts only the monitoring services affected by configuration changes.
- Verifies service health, Prometheus targets, alert rules, and Alertmanager discovery.
- Attempts to restore the previous configuration if deployment verification fails.

The rollback testing documentation explains the test approach and its limitations.

---

## Testing and Verification

Testing and verification have been performed across the application, monitoring stack, and log ingestion components. The project uses a combination of automated CI/CD checks, deployment-time validation, and manual verification.

### Application Verification

Application verification includes:

- Automated Docker image build and HTTP smoke testing during GitHub Actions execution.
- Container health checks during application deployment.
- Verification of successful application deployment.
- Rollback testing to verify recovery when deployment fails.

Pull requests targeting `main` run the build and smoke test without deploying the application to AWS.

### Monitoring Verification

Monitoring verification includes:

- Prometheus target status and availability checks.
- Prometheus configuration and alert-rule validation.
- Grafana accessibility checks.
- Alertmanager configuration and service checks.
- Email notification testing.

The Prometheus configuration currently defines five scrape targets and eight alert rules.

### Log Ingestion Verification

The log ingestion path has been tested using sample journal events generated on the Cribl Edge workers.

Test events included:

```text
CRIBL_E2E_TEST_WORKER1_AFTER_REBOOT_20261223
CRIBL_E2E_TEST_WORKER2_HEALTH_CHECK_20261223
```

The expected events were observed in Cribl Cloud Live Data with project, environment, source, platform, service, and pipeline metadata.

This provides evidence that the tested events were collected, processed, enriched, and delivered to Cribl Stream.

### Data Processing Verification

The repository contains both Python ETL and AWS Glue transformation implementations.

A Parquet output was previously observed during project testing. However, the exact execution path responsible for that output has not been confirmed.

For this reason, the README does not attribute that result to either implementation.

### Rollback Testing

Both application and monitoring deployment processes implement rollback mechanisms to recover from unsuccessful deployments.

The application deployment process attempts to restore the previously deployed image when deployment verification fails.

The monitoring rollback test uses an isolated test harness and simulated service checks. It should not be interpreted as a complete production failure simulation.

Further details are available in:

[`docs/testing/rollback-testing.md`](docs/testing/rollback-testing.md)

---

## Worker Recovery and Operations

The project includes an operational guide documenting the investigation and recovery of the two Cribl Edge workers.

The guide covers:

- Worker health symptoms.
- SSM connectivity problems.
- Resource utilization investigation.
- Cribl Edge service verification.
- Recovery through instance reboot.
- Post-recovery resource checks.
- Test event validation.
- Prometheus alert configuration.
- Operational recommendations.

The recovery investigation did not establish a definitive root cause for the earlier worker instability.

The guide also documents the post-recovery health checks and the observed system resource measurements.

See:

[`docs/operations/worker-recovery-and-health-checks.md`](docs/operations/worker-recovery-and-health-checks.md)

---

## Repository Structure

```text
aws-dataops-observability-pipeline/
│
├── .github/
│   ├── scripts/
│   │   └── deploy-monitoring.sh
│   │
│   └── workflows/
│       └── ci.yml
│
├── app/
│   └── index.html
│
├── docs/
│   ├── operations/
│   │   ├── worker-recovery-and-health-checks.md
│   │   └── etl-and-monitoring-operations.md
│   │
│   └── testing/
│       └── rollback-testing.md
│
├── etl/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── src/
│   │   └── etl/
│   │       ├── main.py
│   │       ├── config.py
│   │       ├── extractor.py
│   │       ├── transformer.py
│   │       └── loader.py
│   │
│   └── tests/
│   	└── __init__.py
│
├── glue/
│   └── scripts/
│       └── transform_logs.py
│
├── monitoring/
│   ├── alertmanager/
│   │   └── alertmanager.yml
│   │
│   └── prometheus/
│       ├── prometheus.yml
│       └── alert-rules.yml
│
├── terraform/
│   ├── .terraform.lock.hcl
│   ├── ecr.tf
│   ├── etl.tf
│   ├── etl_user_data.sh
│   ├── firehose.tf
│   ├── github_actions.tf
│   ├── glue.tf
│   ├── iam.tf
│   ├── kinesis.tf
│   ├── main.tf
│   ├── outputs.tf
│   ├── providers.tf
│   ├── s3.tf
│   ├── user_data.sh
│   ├── user_data_workers.sh
│   ├── variables.tf
│   └── workers.tf
│
├── Dockerfile
├── docker-compose.yml
├── nginx.conf
├── decode_kinesis.py
├── .gitignore
└── README.md
```

Local Terraform state, backup files, temporary test data, virtual environments, and generated cache files are intentionally excluded from the documented repository structure.

---

## Prerequisites

Before deploying the project, ensure that the following tools and services are available.

### Local Environment

- Ubuntu 22.04 LTS or another compatible Linux environment.
- Git.
- Docker.
- Docker Compose.
- Terraform.
- AWS CLI.
- Python 3.

### AWS Requirements

- An AWS account.
- Appropriate IAM permissions.
- An AWS region configured for the deployment.
- An existing Kinesis Data Stream for the Cribl ingestion path.
- Access to AWS Systems Manager.
- Permissions to provision the required EC2, IAM, ECR, S3, Firehose, and Glue resources.

### External Services

- GitHub repository.
- GitHub Actions enabled.
- GitHub OIDC integration configured in AWS.
- Cribl Cloud account and configured Edge/Stream environment.
- Gmail SMTP configuration for Alertmanager email notifications.

---

## Deployment Guide

### 1. Clone the Repository

```bash
git clone https://github.com/MohammedZayed1/aws-dataops-observability-pipeline.git

cd aws-dataops-observability-pipeline
```

### 2. Configure AWS CLI

Configure your AWS credentials using a secure method.

```bash
aws configure
```

Verify the authenticated identity:

```bash
aws sts get-caller-identity
```

Local Terraform operations use the configured AWS identity. GitHub Actions uses its separately configured IAM role and OIDC federation for AWS authentication.

Do not commit AWS credentials or local credential files.

### 3. Initialize Terraform

Navigate to the Terraform directory:

```bash
cd terraform
```

Initialize Terraform:

```bash
terraform init
```

### 4. Review the Terraform Plan

```bash
terraform plan
```

Carefully review the proposed infrastructure changes before applying them.

> **Important:** This Terraform configuration references an existing Kinesis Data Stream. Before applying changes, carefully inspect the execution plan, particularly any proposed resource replacements or deletions. Confirm that existing resources and their dependencies will not be unintentionally modified or destroyed.

### 5. Apply Infrastructure

```bash
terraform apply
```

Review the plan and explicitly approve the changes when prompted.

### 6. Deploy the Application

After the infrastructure is ready, use the configured GitHub Actions workflow to build and deploy the application.

### 7. Verify Monitoring

Verify that:

- Prometheus is accessible.
- The configured scrape targets are healthy.
- Grafana is accessible.
- Alertmanager is accessible.
- Email notifications work as expected.

### 8. Verify Log Ingestion

Verify the Cribl Edge workers and the Cribl Stream processing pipeline.

Generate a test journal event and confirm that it appears in Cribl Cloud Live Data.

Verify delivery to the configured Kinesis stream and, where end-to-end delivery has been confirmed, verify the corresponding records in the S3 data lake.

### 9. Run Data Transformation

The Python ETL application supports dry-run execution and an explicit write mode.

Follow the ETL application's configuration and dependency requirements before executing it.

The AWS Glue script is a separate transformation implementation and requires an appropriately configured and available Glue job.

---

## Security Practices

Security is considered throughout the infrastructure and deployment design.

The project applies the following practices:

- IAM roles and instance profiles for AWS service access.
- GitHub OIDC authentication instead of long-lived AWS access keys in GitHub Actions.
- AWS Systems Manager for remote EC2 administration.
- Restricted inbound access for the ETL EC2 instance.
- Encrypted EBS root volume for the ETL instance.
- S3 server-side encryption using AES-256.
- S3 bucket versioning.
- S3 public access blocking.
- Local environment files for sensitive configuration.
- Exclusion of Terraform state and secrets from version control.

Sensitive values such as AWS credentials, SMTP passwords, private keys, and environment-specific secrets must never be committed to GitHub.

---

## Known Limitations and Future Improvements

The project is an evolving engineering implementation. The following items represent areas for further development.

### Data Pipeline Automation

- Enable and validate recurring Python ETL execution after operational review and approval.
- Evaluate whether Python ETL or AWS Glue should remain the long-term transformation approach.
- Consider event-driven orchestration where appropriate.
- Expand retry, failure handling, and recovery mechanisms.
- Extend end-to-end validation to cover ongoing ingestion and transformation scenarios.

### Data Quality and Analytics

- Expand data validation and schema evolution handling.
- Strengthen automated ETL unit and integration test coverage.
- Add data quality checks for transformed records.
- Expand Athena queries and analytical use cases for curated Parquet data.
- Improve Glue Data Catalog integration if additional downstream services are introduced.

### Monitoring and Observability

- Expand Prometheus dashboards and infrastructure metrics.
- Review alert thresholds and overlapping general and worker-specific rules.
- Extend monitoring coverage to additional infrastructure components.
- Introduce ETL-specific metrics for processing success, failures, and throughput.
- Improve operational visibility into ingestion and transformation failures.
- Establish resource utilization baselines for the monitoring, ETL, and worker instances.

### DevOps Improvements

- Expand automated testing in GitHub Actions.
- Improve deployment verification and rollback coverage.
- Introduce infrastructure validation and security scanning into CI/CD.
- Improve infrastructure documentation and operational runbooks.

---

## Documentation

| Document | Description |
|---|---|
| [Worker Recovery and Health Checks](docs/operations/worker-recovery-and-health-checks.md) | Cribl Edge worker investigation, recovery, and post-recovery validation |
| [ETL and Monitoring Operations](docs/operations/etl-and-monitoring-operations.md) | Python ETL operations, systemd scheduling, Athena validation, monitoring, and alerting |
| [Rollback Testing](docs/testing/rollback-testing.md) | Application and monitoring rollback testing approach and limitations |

---

## Author

**Mohammed Zayed**

DevOps Engineer

GitHub: [MohammedZayed1](https://github.com/MohammedZayed1)

Project Repository: [aws-dataops-observability-pipeline](https://github.com/MohammedZayed1/aws-dataops-observability-pipeline)

---

*This project is developed as a practical demonstration of DevOps, DataOps, cloud infrastructure automation, log ingestion, data processing, and observability practices using AWS and open-source technologies.*
