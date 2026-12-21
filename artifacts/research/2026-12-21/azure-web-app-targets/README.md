# Web App deployment targets

Use the Azure resource name for deployment and a verified hostname for
the readiness check. The [App Service API](https://github.com/Azure/azure-rest-api-specs/blob/adb3a0037d49624c02c92702b8f780062858991e/specification/web/resource-manager/Microsoft.Web/AppService/stable/2026-09-01/openapi.json)
defines SiteProperties.defaultHostName as read-only and supports generated
hostname uniqueness scopes. The SHA-256 of that specification is
`5a535620c6270f99feac42ffc256ad817981122779af2954ae6e961de5277173`.

When migrating, add healthHost to each deploy-template.yml call. Keep the
host paired with the environment and app name. Replace the reserved .invalid
hosts with each app's hostname. Verify the routes against disposable targets.
A successful HTTP response alone cannot identify the deployed revision.

## Source and verification

The [v1.0.0 guide](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-generator/docs/templates-guide.md)
was byte-identical at 276af751e659315aaf56d3ad13d7c26f4e72e28a.
Of its 30 YAML blocks, 29 parsed. The final debug step includes a colon
followed by a space in an unquoted YAML scalar. The maintained guide uses
a block scalar and an environment variable. Its 11 YAML blocks parsed.
The original matrix interpolates image and runtime values into identifiers.
The maintained matrix uses separate identifiers and values.

Run `python -m pytest -q tests/test_azure_pipeline_examples.py` on Linux.
The tests follow each host from caller to deployment hook and exercise the
shared health step on a local HTTP server. Replacing a production host with
the staging host or deriving it from the app name must fail the wiring checks.
Azure template expansion, DNS routing and live promotion remain unverified.
