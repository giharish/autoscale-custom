# Procedure

Use this checklist to reproduce the custom-metric autoscaling flow.

## 1. Prepare the Web Instance

1. Launch or select an OCI compute instance that runs Apache HTTPD.
2. Install Apache and enable `mod_status`.
3. Restrict `/server-status` to localhost or a trusted private subnet.
4. Validate that `BusyWorkers` and `IdleWorkers` are visible:

```bash
curl http://127.0.0.1/server-status?auto
```

## 2. Publish Apache Worker Metrics

1. Install Python dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install oci python-dotenv
```

2. Copy the environment example:

```bash
cp config/metric_collector.env.example .env
```

3. Update the `.env` file with your region, compartment OCID, and metric namespace.
4. Run the collector:

```bash
python scripts/publish_httpd_workers_metric.py
```

5. Confirm that the custom metric appears in OCI Monitoring.

## 3. Configure IAM

Create dynamic groups and policies for:

- The Apache compute instance to publish custom metrics.
- The OCI Function to inspect and update the target instance pool.

See [policies/iam-policies.md](../policies/iam-policies.md).

## 4. Create Monitoring Alarms

Example scale-out condition:

```text
BusyWorkers[1m].mean() > 80
```

Example scale-in condition:

```text
BusyWorkers[5m].mean() < 20
```

Connect each alarm to OCI Notifications and route the notification to the correct OCI Function.

## 5. Deploy the Function

1. Update `function/func.yaml` with your instance pool OCID and bounds.
2. Deploy with the Fn CLI:

```bash
cd function
fn deploy --app <your-functions-app-name>
```

3. Configure scale direction:

```bash
fn config function <app-name> apache-pool-scaler SCALE_ACTION out
```

For scale-in, deploy a second function or configure a separate function with `SCALE_ACTION=in`.

## 6. Test End to End

1. Generate load against Apache.
2. Watch the custom metric in OCI Monitoring.
3. Confirm the alarm transitions to firing.
4. Confirm the function invocation.
5. Confirm instance pool size changes.
6. Stop load and verify scale-in behavior.

## 7. Production Hardening

- Add cooldown logic to avoid repeated scaling.
- Add a deadband between scale-out and scale-in thresholds.
- Use a longer evaluation window for scale-in.
- Send function logs to OCI Logging.
- Create dashboards for worker count, pool size, and function invocations.
- Keep all OCIDs and tenancy-specific values out of source control.
