# Azure Pipelines host jobs

A matrix entry changes a job only when the job uses its values. The previous
regular job always selected Ubuntu. The revised pool consumes imageName,
then each job selects Node, installs from the lockfile and builds. The separate
runtime matrix in the best practices guide now selects Node for each test run.

## PostgreSQL integration

The [service example](../../../../included/improved/skills/azure-pipelines-generator/docs/yaml-schema.md#service-containers)
uses a host job. The previous example used a container hostname and requested
a database that the service was never configured to create.

In [Azure Pipelines Agent v5.282.0](https://github.com/microsoft/azure-pipelines-agent/tree/2d408e314fdb7aed11ad36871d5c08b8c52c38b9/src/Agent.Worker),
JobRunner expands sidecar environment variables. DockerCommandManager passes
the port mapping to Docker. DockerUtil parses the assigned port, and
ContainerOperationProvider publishes it under the service alias and checks
service health. The prefix in Constants.cs is agent.services.

The local replay used Docker Engine 29.10.2, Node 24.22.3, npm 11.19.1 and pg
8.23.1. The [official image list](https://github.com/docker-library/official-images/blob/b183f1b98ab44c12e4dd74e5840972c15b22b706/library/postgres)
included postgres:19.0-alpine3.25. The pulled image digest was
`sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8`.

1. Install the locked pg dependency with npm ci. Start a disposable service
   with the example's environment, loopback mapping and health options.
   Supply a fresh database password through the process environment.
2. Wait for healthy status. Use the actual port reported by Docker for the
   job's PGPORT. In npm test, connect with the pg client, verify the current
   database and user, then insert and read back a row in a temporary table.
3. Repeat with a nonexistent database, restore the original target and rerun.
   Remove the service and its anonymous volume.

The three exit codes were 0, 1 and 0. Both successful runs read back the row.
This replay substituted the host port locally. It did not run an Azure agent,
compile a hosted plan or execute the OS matrix.

## Source scope

At [v1.0.0](https://github.com/akin-ozer/cc-devops-skills/tree/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/azure-pipelines-generator/docs)
and 276af751e659315aaf56d3ad13d7c26f4e72e28a both upstream guides matched
byte for byte across revisions. In the schema guide, three expression lists
and a combined include and extends illustration were not standalone YAML.
All 27 maintained schema blocks and 18 maintained best practices blocks parsed.
The best practices review covers job behavior and leaves the security section
unreviewed. The mirror was unchanged.
