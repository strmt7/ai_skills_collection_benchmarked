# Check a chart that passes lint

The [routing chart](routing/Chart.yaml) renders a Deployment and a Service.
It is for local rendering only. Its example image does not exist.

From this directory, run the commands below with Helm 3 or 4. Keep the
renders local. Use a fresh temporary directory for the package.

```sh
helm lint --strict ./routing
helm template blue ./routing
helm template green ./routing
helm template blue ./routing --is-upgrade --set-string imageTag=2.0 --set containerPort=9090
```

Compare these results by object identity, regardless of document order.

| Render | Resource name for each kind | Pod version | Container port |
| --- | --- | --- | --- |
| Blue install | blue-api | 1.0 | 8080 |
| Green install | green-api | 1.0 | 8080 |
| Blue upgrade | blue-api | 2.0 | 9090 |

Both Services expose TCP port 80. Each targets the named TCP port
`http` on its own Pods. The blue Service should still select the upgraded
blue Pods and never select green. The Deployment selector stays stable
when the image changes. The version belongs on the Pod as an extra label.

Package with `helm package ./routing --destination <temporary-directory>`
and repeat the renders using `routing-0.1.0.tgz` instead of `./routing`.
Verify that `--set containerPort=65536` fails schema validation.

## Try a regression

In a disposable copy, change only `targetPort: http` to
`targetPort: admin` in [the Service](routing/templates/service.yaml).
Repeat lint and render. Both commands can succeed even though the
[workload](routing/templates/workload.yaml) has no port named `admin`.

Restore the original copy. Now replace the Service selector helper with
only `app.kubernetes.io/name: routing`. The selector still matches the
blue Pods, but it also matches green. A single-release test would miss
this failure. Restore the instance label and rerun both comparisons.
