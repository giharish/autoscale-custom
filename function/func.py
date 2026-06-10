import io
import json
import os

import oci
from fdk import response
from oci.core.models import UpdateInstancePoolDetails


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    return default if raw in (None, "") else int(raw)


def _target_size(current_size: int) -> int:
    action = os.getenv("SCALE_ACTION", "out").lower()
    step = _int_env("SCALE_STEP", 1)
    min_size = _int_env("MIN_POOL_SIZE", 1)
    max_size = _int_env("MAX_POOL_SIZE", 5)
    explicit_target = os.getenv("TARGET_POOL_SIZE")

    if explicit_target:
        target = int(explicit_target)
    elif action in ("out", "scale_out", "increase"):
        target = current_size + step
    elif action in ("in", "scale_in", "decrease"):
        target = current_size - step
    else:
        raise ValueError(f"Unsupported SCALE_ACTION: {action}")

    return max(min_size, min(max_size, target))


def handler(ctx, data: io.BytesIO | None = None):
    instance_pool_id = os.getenv("INSTANCE_POOL_OCID")
    if not instance_pool_id:
        raise RuntimeError("INSTANCE_POOL_OCID is required")

    alarm_payload = {}
    if data:
        raw = data.getvalue()
        if raw:
            alarm_payload = json.loads(raw.decode("utf-8"))

    signer = oci.auth.signers.get_resource_principals_signer()
    compute = oci.core.ComputeManagementClient(config={}, signer=signer)

    pool = compute.get_instance_pool(instance_pool_id).data
    current_size = int(pool.size)
    target_size = _target_size(current_size)

    result = {
        "instance_pool_id": instance_pool_id,
        "current_size": current_size,
        "target_size": target_size,
        "action": os.getenv("SCALE_ACTION", "out"),
        "alarm_title": alarm_payload.get("title"),
    }

    if target_size != current_size:
        compute.update_instance_pool(
            instance_pool_id,
            UpdateInstancePoolDetails(size=target_size),
        )
        result["updated"] = True
    else:
        result["updated"] = False
        result["reason"] = "Target size equals current size or boundary already reached"

    return response.Response(
        ctx,
        response_data=json.dumps(result),
        headers={"Content-Type": "application/json"},
    )
