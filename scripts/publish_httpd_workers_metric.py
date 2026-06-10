#!/usr/bin/env python3
"""Publish Apache HTTPD worker metrics to OCI Monitoring."""

from __future__ import annotations

import os
import socket
import urllib.request
from datetime import datetime, timezone

import oci
from dotenv import load_dotenv
from oci.monitoring.models import Datapoint, MetricDataDetails, PostMetricDataDetails


def env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def fetch_apache_status(url: str) -> dict[str, str]:
    with urllib.request.urlopen(url, timeout=5) as response:
        raw_body = response.read().decode("utf-8")

    status: dict[str, str] = {}
    for line in raw_body.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        status[key.strip()] = value.strip()
    return status


def build_monitoring_client(region: str) -> oci.monitoring.MonitoringClient:
    auth_mode = os.getenv("OCI_AUTH_MODE", "config_file").lower()
    endpoint = f"https://telemetry-ingestion.{region}.oraclecloud.com"

    if auth_mode == "instance_principal":
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        client = oci.monitoring.MonitoringClient(config={"region": region}, signer=signer)
    else:
        profile = os.getenv("OCI_CONFIG_PROFILE", "DEFAULT")
        config = oci.config.from_file(profile_name=profile)
        client = oci.monitoring.MonitoringClient(config)

    client.base_client.set_region(region)
    client.base_client.endpoint = endpoint
    return client


def metric(name: str, value: float, namespace: str, compartment_id: str, resource_group: str) -> MetricDataDetails:
    now = datetime.now(timezone.utc)
    dimensions = {
        "hostname": os.getenv("METRIC_DIMENSION_HOSTNAME", socket.gethostname()),
        "environment": os.getenv("METRIC_DIMENSION_ENVIRONMENT", "demo"),
    }

    return MetricDataDetails(
        namespace=namespace,
        compartment_id=compartment_id,
        resource_group=resource_group,
        name=name,
        dimensions=dimensions,
        datapoints=[Datapoint(timestamp=now, value=value)],
    )


def main() -> None:
    load_dotenv()

    region = env("OCI_REGION")
    compartment_id = env("OCI_COMPARTMENT_OCID")
    namespace = env("METRIC_NAMESPACE", "apache_httpd")
    resource_group = env("METRIC_RESOURCE_GROUP", "autoscaling")
    status_url = env("APACHE_STATUS_URL", "http://127.0.0.1/server-status?auto")

    status = fetch_apache_status(status_url)
    busy_workers = float(status.get("BusyWorkers", "0"))
    idle_workers = float(status.get("IdleWorkers", "0"))

    client = build_monitoring_client(region)
    payload = PostMetricDataDetails(
        metric_data=[
            metric("BusyWorkers", busy_workers, namespace, compartment_id, resource_group),
            metric("IdleWorkers", idle_workers, namespace, compartment_id, resource_group),
        ]
    )

    result = client.post_metric_data(payload)
    failed = getattr(result.data, "failed_metrics", None)
    if failed:
        raise RuntimeError(f"Failed to publish one or more metrics: {failed}")

    print(f"Published BusyWorkers={busy_workers} IdleWorkers={idle_workers}")


if __name__ == "__main__":
    main()
