# Building Custom-Metric Autoscaling on OCI with Apache HTTPD, Monitoring, and Functions

Autoscaling usually works best when the scaling signal reflects the real pressure on the application. CPU and memory are useful, but for an Apache HTTPD workload, worker pressure can be a more direct indicator of whether the web tier is close to saturation.

In this post, I will walk through a custom autoscaling pattern on Oracle Cloud Infrastructure using Apache HTTPD worker metrics, OCI Monitoring, OCI Alarms, OCI Notifications, and OCI Functions.

The complete GitHub repository for this walkthrough is here:

```text
https://github.com/<your-github-user>/<your-repo-name>
```

## Problem Statement

The goal is to scale an OCI instance pool based on Apache HTTPD worker utilization instead of relying only on infrastructure metrics.

Apache exposes useful runtime values through `mod_status`, including:

- `BusyWorkers`
- `IdleWorkers`
- request rate
- traffic rate
- server uptime

For autoscaling, `BusyWorkers` is especially useful because it tells us how much of the Apache worker capacity is actively serving traffic.

## Architecture

The implementation uses this flow:

1. Apache HTTPD exposes runtime worker statistics through `/server-status?auto`.
2. A Python collector runs on the instance and reads the status endpoint.
3. The collector publishes `BusyWorkers` and `IdleWorkers` to OCI Monitoring as custom metrics.
4. OCI Monitoring alarms evaluate the custom metric.
5. When an alarm fires, OCI Notifications invokes an OCI Function.
6. The function updates the configured OCI instance pool size.

```mermaid
flowchart LR
    A["Apache HTTPD instance"] --> B["mod_status"]
    B --> C["Python collector"]
    C --> D["OCI Monitoring"]
    D --> E["OCI Alarm"]
    E --> F["OCI Notifications"]
    F --> G["OCI Function"]
    G --> H["OCI Instance Pool"]
```

## Key OCI Services Used

The solution uses the following OCI services:

- OCI Compute for the Apache web instances.
- OCI Instance Pools for horizontal scaling.
- OCI Monitoring for custom metric ingestion.
- OCI Alarms for threshold evaluation.
- OCI Notifications for event routing.
- OCI Functions for scaling logic.
- IAM dynamic groups and policies for secure service-to-service access.

## Why Use Apache Worker Metrics?

CPU-based scaling is simple, but it does not always describe user-facing pressure accurately.

For example, an Apache instance may have low CPU while still running out of available workers because requests are waiting on network, backend, or I/O activity. In that case, scaling based on `BusyWorkers` can respond closer to the real bottleneck.

This makes Apache worker metrics a practical signal for web-tier autoscaling.

## Step 1: Enable Apache Status

Apache's `mod_status` module exposes worker statistics. The endpoint should be restricted to localhost or a private subnet.

Example status configuration:

```apache
<Location "/server-status">
    SetHandler server-status
    Require local
</Location>

ExtendedStatus On
```

After restarting Apache, validate the endpoint:

```bash
curl http://127.0.0.1/server-status?auto
```

The response should include values similar to:

```text
BusyWorkers: 12
IdleWorkers: 138
```

## Step 2: Publish Custom Metrics to OCI Monitoring

The collector reads the Apache status endpoint, extracts the worker values, and posts them to OCI Monitoring.

The GitHub repository contains the collector here:

```text
scripts/publish_httpd_workers_metric.py
```

The important configuration values are:

```bash
OCI_REGION=ap-mumbai-1
OCI_COMPARTMENT_OCID=ocid1.compartment.oc1..replace-me
METRIC_NAMESPACE=apache_httpd
METRIC_RESOURCE_GROUP=autoscaling
APACHE_STATUS_URL=http://127.0.0.1/server-status?auto
```

Once the collector runs successfully, the custom metrics appear in OCI Monitoring under the configured namespace.

## Step 3: Create Monitoring Alarms

Create separate alarms for scale out and scale in.

Example scale-out condition:

```text
BusyWorkers[1m].mean() > 80
```

Example scale-in condition:

```text
BusyWorkers[5m].mean() < 20
```

The longer scale-in window helps avoid shrinking the pool too quickly during short dips.

## Step 4: Invoke OCI Functions from Alarms

The alarm sends a notification through OCI Notifications. The notification invokes an OCI Function that performs the scaling action.

The function reads the current instance pool size, calculates the next target size, applies min/max boundaries, and updates the pool.

Configuration values:

```bash
INSTANCE_POOL_OCID=ocid1.instancepool.oc1..replace-me
SCALE_ACTION=out
SCALE_STEP=1
MIN_POOL_SIZE=1
MAX_POOL_SIZE=5
```

For scale-in, deploy a second function or configure a separate function with:

```bash
SCALE_ACTION=in
```

## Step 5: IAM and Security

The implementation should use dynamic groups and resource principals rather than hardcoded credentials.

At a high level:

- The Apache instance needs permission to publish custom metrics.
- The OCI Function needs permission to inspect and update the instance pool.
- The function should only have access to the compartment and resources it needs.

The repository includes sample policy text in:

```text
policies/iam-policies.md
```

## Operational Considerations

A few improvements are worth adding before production:

- Cooldown logic to avoid repeated scale actions.
- A deadband between scale-out and scale-in thresholds.
- Separate dashboards for worker count, alarm state, function invocations, and pool size.
- Logging for each scaling decision.
- Conservative min/max limits until the behavior is validated.

## Lessons Learned

Custom metrics make autoscaling more application-aware. In this case, Apache worker pressure is closer to the application experience than a generic CPU threshold.

OCI Monitoring and OCI Functions provide a flexible way to connect that signal to infrastructure actions without running a separate controller.

The pattern is also reusable. Instead of Apache workers, the same approach can be used for queue depth, active sessions, request latency, batch backlog, or any other metric that better represents application demand.

## GitHub Repository

The full code and setup procedure are available here:

```text
https://github.com/<your-github-user>/<your-repo-name>
```

Before publishing, replace the placeholder values with your repository URL and tenancy-specific details.

## Conclusion

Autoscaling becomes more useful when it understands the workload. By combining Apache HTTPD worker metrics with OCI Monitoring, OCI Alarms, Notifications, and Functions, we can build a simple custom autoscaling controller that reacts to real web-tier pressure.

This is a lightweight pattern, but it is powerful enough to adapt to many application-specific signals.
