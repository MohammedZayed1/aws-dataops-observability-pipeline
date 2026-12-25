#!/bin/bash

set -euxo pipefail

exec > >(tee /var/log/etl-bootstrap.log | logger -t etl-bootstrap -s 2>/dev/console) 2>&1

echo "Starting ETL EC2 bootstrap..."

# Update package metadata
dnf update -y

# Install Docker and required utilities
dnf install -y docker git python3

# Start Docker automatically
systemctl enable --now docker

# Create the ETL application directory
mkdir -p /opt/dataops/etl

# Set appropriate ownership
chmod 755 /opt/dataops/etl

echo "ETL EC2 bootstrap completed successfully."
