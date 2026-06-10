# IAM Policy Examples

These examples are intentionally generic. Replace compartment names, dynamic group names, and OCIDs with values from your tenancy.

## Dynamic Group for Apache Metric Publisher

Example matching rule for one compute instance:

```text
ANY {instance.id = 'ocid1.instance.oc1..replace-me'}
```

Policy:

```text
Allow dynamic-group ApacheMetricPublishers to use metrics in compartment <compartment-name>
```

If the metric is posted to a different compartment, grant access there instead.

## Dynamic Group for Function Resource Principal

Example matching rule for functions in a compartment:

```text
ALL {resource.type = 'fnfunc', resource.compartment.id = 'ocid1.compartment.oc1..replace-me'}
```

Policies:

```text
Allow dynamic-group ApachePoolScalerFunctions to inspect instance-pools in compartment <compartment-name>
Allow dynamic-group ApachePoolScalerFunctions to manage instance-pools in compartment <compartment-name>
Allow dynamic-group ApachePoolScalerFunctions to read metrics in compartment <compartment-name>
```

For tighter security, scope the policy to the exact compartment and avoid broad tenancy-level grants.

## Notes

- Use resource principals for OCI Functions.
- Use instance principals for the collector if you do not want OCI config files on the web instance.
- Avoid committing API keys, private keys, or local OCI CLI config.
