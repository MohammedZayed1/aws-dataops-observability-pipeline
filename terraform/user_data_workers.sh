#!/bin/bash

set -euo pipefail

exec > >(tee /var/log/user-data-workers.log | logger -t user-data-workers -s 2>/dev/console) 2>&1

echo "Starting worker bootstrap..."

# Update system packages
dnf update -y

# Install required utilities
dnf install -y curl wget tar

# Create Node Exporter system user
id node_exporter &>/dev/null || \
  useradd --no-create-home --shell /sbin/nologin node_exporter

# Download Node Exporter
NODE_EXPORTER_VERSION="1.9.1"

cd /tmp

curl -fsSLO \
  "https://github.com/prometheus/node_exporter/releases/download/v${NODE_EXPORTER_VERSION}/node_exporter-${NODE_EXPORTER_VERSION}.linux-amd64.tar.gz"

tar -xzf "node_exporter-${NODE_EXPORTER_VERSION}.linux-amd64.tar.gz"

install -m 0755 \
  "node_exporter-${NODE_EXPORTER_VERSION}.linux-amd64/node_exporter" \
  /usr/local/bin/node_exporter

chown node_exporter:node_exporter /usr/local/bin/node_exporter

# Create systemd service
cat > /etc/systemd/system/node_exporter.service <<'EOF'
[Unit]
Description=Prometheus Node Exporter
After=network-online.target
Wants=network-online.target

[Service]
User=node_exporter
Group=node_exporter
Type=simple
ExecStart=/usr/local/bin/node_exporter
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Enable and start Node Exporter
systemctl daemon-reload
systemctl enable --now node_exporter

# Verify service
systemctl is-active --quiet node_exporter

echo "Worker bootstrap completed successfully."
