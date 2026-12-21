# Verify overrides without a cluster

The [sample chart](sample/Chart.yaml) uses an intentionally unavailable
example image. Render it locally. Do not install it. Run from this directory
with a disposable output directory for the package. Replace OUT with that
directory. The example was tested with Helm 3.22.2 and 4.3.3.

```sh
helm lint --strict ./sample
helm template demo ./sample
helm template demo ./sample --set replicaCount=0,config.enabled=false
helm template demo ./sample --set-string config.message=false
helm package ./sample --destination OUT
helm template demo OUT/sample-0.1.0.tgz --set replicaCount=0,config.enabled=false
```

| Case | Expected result |
| --- | --- |
| Defaults | One replica and a ConfigMap with message `hello` |
| Zero and false | Zero replicas, no ConfigMap, no environment reference and no checksum |
| String message | The ConfigMap stores the string `false` and the pod checksum changes |
| Repeated render | Identical objects when inputs are unchanged |

Try each of these flags separately with `helm template demo ./sample`.
The [schema](sample/values.schema.json) must reject each case.

- `--set replicaCount=-1`
- `--set-string replicaCount=0`
- `--set-string config.enabled=false`
- `--set config.message=false`
- `--set replicas=2`

The last case catches a misspelled override. This small standalone chart
closes its schema to unknown keys. Account for dependency values and
shared global configuration before applying that restriction elsewhere.
