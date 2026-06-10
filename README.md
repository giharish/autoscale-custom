# Building Custom-Metric Autoscaling on OCI with Apache HTTPD, Monitoring, and Functions

This repository contains a reference implementation for autoscaling an OCI instance pool from a custom Apache HTTPD worker metric.

The pattern is:

1. Apache exposes worker usage through `mod_status`.
2. A lightweight Python collector reads `BusyWorkers` and `IdleWorkers`.
3. The collector publishes those values as custom metrics to OCI Monitoring.
4. OCI Monitoring alarms trigger an OCI Function.
5. The function adjusts an OCI instance pool size within configured min/max limits.

> Replace the placeholder OCIDs, compartment IDs, and region values before running this in your tenancy.

## Repository Layout

```text
.
├── README.md
├── blog/
│   └── medium-draft.md
├── config/
│   └── metric_collector.env.example
├── diagrams/
│   └── architecture.mmd
├── docs/
│   └── procedure.md
├── function/
│   ├── func.py
│   ├── func.yaml
│   └── requirements.txt
├── policies/
│   └── iam-policies.md
└── scripts/
    ├── install_apache_status.sh
    └── publish_httpd_workers_metric.py
```

## Architecture

```mermaid
flowchart LR
    A["Apache HTTPD instance"] --> B["mod_status /server-status?auto"]
    B --> C["Python metric collector"]
    C --> D["OCI Monitoring custom metric"]
    D --> E["OCI Alarm"]
    E --> F["OCI Notifications"]
    F --> G["OCI Function"]
    G --> H["OCI Instance Pool"]
```

## Prerequisites

- OCI tenancy access
- OCI compartment for compute, monitoring, functions, and policies
- OCI CLI configured on the Apache instance, or instance principal permissions
- Apache HTTPD installed on the web instance
- Python 3.9 or later
- OCI Python SDK
- OCI Functions application with resource principal enabled
- OCI instance pool that the function is allowed to resize

## Quick Start

### 1. Enable Apache status

On the Apache instance:

```bash
sudo bash scripts/install_apache_status.sh
```

Validate:

```bash
curl http://127.0.0.1/server-status?auto
```

You should see fields such as `BusyWorkers` and `IdleWorkers`.

### 2. Configure the metric collector

```bash
cp config/metric_collector.env.example .env
```

Edit `.env`:

```bash
OCI_REGION=ap-mumbai-1
OCI_COMPARTMENT_OCID=ocid1.compartment.oc1..replace-me
METRIC_NAMESPACE=apache_httpd
METRIC_RESOURCE_GROUP=autoscaling
APACHE_STATUS_URL=http://127.0.0.1/server-status?auto
```

### 3. Publish a test metric

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install oci python-dotenv
python scripts/publish_httpd_workers_metric.py
```

### 4. Schedule metric publishing

For a simple test, run the collector every minute with cron:

```cron
* * * * * /path/to/repo/.venv/bin/python /path/to/repo/scripts/publish_httpd_workers_metric.py >> /var/log/httpd-worker-metrics.log 2>&1
```

For production, consider running it as a systemd timer.

### 5. Create OCI Monitoring alarms

Create one alarm for scale out, for example:

```text
BusyWorkers[1m].mean() > 80
```

Create another alarm for scale in, for example:

```text
BusyWorkers[5m].mean() < 20
```

Route each alarm through OCI Notifications to the corresponding OCI Function.

### 6. Deploy the scaling function

From the `function/` directory:

```bash
fn deploy --app <your-functions-app-name>
```

Set function configuration:

```bash
fn config function <app-name> apache-pool-scaler INSTANCE_POOL_OCID ocid1.instancepool.oc1..replace-me
fn config function <app-name> apache-pool-scaler SCALE_ACTION out
fn config function <app-name> apache-pool-scaler SCALE_STEP 1
fn config function <app-name> apache-pool-scaler MIN_POOL_SIZE 1
fn config function <app-name> apache-pool-scaler MAX_POOL_SIZE 5
```

For scale-in, deploy a second function or override `SCALE_ACTION=in`.

## Safety Notes

- Keep min/max pool sizes conservative during testing.
- Use separate alarms for scale out and scale in.
- Add cooldown logic if your workload is spiky.
- Prefer dynamic groups and resource principals over long-lived user keys.
- Do not commit private keys, `.env`, OCI config files, or tenancy-specific secrets.

## Blog Draft

A Medium-ready draft is available at [blog/medium-draft.md](blog/medium-draft.md).

## License

Add your preferred license before publishing.
