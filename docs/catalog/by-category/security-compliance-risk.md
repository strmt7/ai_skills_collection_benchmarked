# Security, compliance & risk

Open a skill guide for workflow steps, verification, and improvement notes.

## dependency-update-bot - Varnan-Tech/opendirectory `packages/cli/skills/dependency-update-bot/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/reddit-verified-gtm-registry/dependency-update-bot.md) · Scans your project for outdated npm, pip, Cargo, Go, or Ruby packages. Runs a CVE security audit. Fetches changelogs, summarizes breaking changes with Gemini, and opens one PR per risk group (patch, minor, major). Includes Diagnosis Mode for install conflicts. Use when asked to update dependencies, check for outdated packages, open dependency PRs, scan for package updates, audit for CVEs, or flag breaking changes.

Sections include Dependency Update Bot, Step 1: Setup Check, Step 2: Detect Outdated Packages, If cargo-outdated not installed: cargo install cargo-outdated, Step 3: Classify by Risk Level.
Includes references.
Ref `default-branch HEAD` at `bc01f7c1c31f`. Included from Reddit r/codex open-source Codex skills signal; GitHub SKILL.md files verified with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/reddit-verified-gtm-registry/dependency-update-bot/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/reddit-verified-gtm-registry/dependency-update-bot/SKILL.md) · [Pinned source](https://github.com/Varnan-Tech/opendirectory/blob/bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4/packages/cli/skills/dependency-update-bot/SKILL.md)

## llms-txt-generator - Varnan-Tech/opendirectory `packages/cli/skills/llms-txt-generator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/reddit-verified-gtm-registry/llms-txt-generator.md) · Generates and maintains a standards-compliant llms.txt file for any website — either by crawling the live site OR by reading the website's codebase directly. Use this skill when asked to create an llms.txt, add AI discoverability to a site, improve GEO (Generative Engine Optimization), make a website readable by AI agents, generate an llms-full.txt, check if a site has llms.txt, or audit a site's AI readiness for.

Sections include llms.txt Generator, Workflow, Step 1: Detect Source — Codebase or Live Site?, Step 2A: Codebase Mode — Read the Repo Directly, Step 2B: Live Site Mode — Get Target URL.
Includes references.
Ref `default-branch HEAD` at `bc01f7c1c31f`. Included from Reddit r/codex open-source Codex skills signal; GitHub SKILL.md files verified with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/reddit-verified-gtm-registry/llms-txt-generator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/reddit-verified-gtm-registry/llms-txt-generator/SKILL.md) · [Pinned source](https://github.com/Varnan-Tech/opendirectory/blob/bc01f7c1c31f0af54c2924c1ec1abbb472ab1df4/packages/cli/skills/llms-txt-generator/SKILL.md)

## security-review - affaan-m/everything-claude-code `.agents/skills/security-review/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/selected-structure-reference/security-review-everything-claude-code.md) · Use this skill when adding authentication, handling user input, working with secrets, creating API endpoints, or implementing payment/sensitive features. Provides comprehensive security checklist and patterns.

Sections include Security Review Skill, When to Activate, Security Checklist, 1. Secrets Management, FAIL: NEVER Do This.
Includes agents metadata.
Ref `v1.10.0` at `846ffb75da9a`. Included from selected repository structure reference with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/selected-structure-reference/security-review-everything-claude-code/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/selected-structure-reference/security-review-everything-claude-code/SKILL.md) · [Pinned source](https://github.com/affaan-m/everything-claude-code/blob/846ffb75da9a5f4e677d927af1ad4a1951652267/.agents/skills/security-review/SKILL.md)

## x-api - affaan-m/everything-claude-code `.agents/skills/x-api/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/selected-structure-reference/x-api.md) · X/Twitter API integration for posting tweets, threads, reading timelines, search, and analytics. Covers OAuth auth patterns, rate limits, and platform-native content posting. Use when the user wants to interact with X programmatically.

Sections include X API, When to Activate, Authentication, OAuth 2.0 Bearer Token (App-Only), Environment setup.
Includes agents metadata.
Ref `v1.10.0` at `846ffb75da9a`. Included from selected repository structure reference with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/selected-structure-reference/x-api/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/selected-structure-reference/x-api/SKILL.md) · [Pinned source](https://github.com/affaan-m/everything-claude-code/blob/846ffb75da9a5f4e677d927af1ad4a1951652267/.agents/skills/x-api/SKILL.md)

## ci-cd - ahmedasmar/devops-claude-skills `ci-cd/skills/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/devops-reference/ci-cd.md) · CI/CD pipeline design, optimization, DevSecOps security scanning, and troubleshooting. Use this skill whenever the user mentions CI/CD, GitHub Actions, GitLab CI, pipelines, workflows, builds, or DevSecOps. Triggers include creating new CI/CD workflows, debugging pipeline failures or flaky tests, implementing SAST/DAST/SCA security scanning, optimizing slow builds with caching or parallelization, setting up.

Sections include CI/CD Pipelines, Core Workflows, 1. Creating a New Pipeline, 1. Fast feedback (lint, format) - <1 min, 2. Unit tests - 1-5 min.
Includes assets, references, scripts.
Ref `default-branch HEAD` at `1489c33ad882`. Included from DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/devops-reference/ci-cd/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/devops-reference/ci-cd/SKILL.md) · [Pinned source](https://github.com/ahmedasmar/devops-claude-skills/blob/1489c33ad8829a11219e423327d6b59f8339cee4/ci-cd/skills/SKILL.md)

## ansible-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/ansible-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/ansible-validator.md) · Validate, lint, audit, or debug Ansible playbooks, roles, inventories, FQCN, tasks.

Sections include Ansible Validator, Overview, Trigger Guidance, When to Use This Skill, Preflight (Run First).
Includes assets, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/ansible-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/ansible-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/ansible-validator/SKILL.md)

## bash-script-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/bash-script-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/bash-script-validator.md) · Validate, lint, audit, or fix bash/shell/.sh scripts via ShellCheck.

Sections include Bash Script Validator, Overview, Trigger Guidance, Trigger Phrases, Non-Trigger Examples.
Includes examples, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/bash-script-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/bash-script-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/bash-script-validator/SKILL.md)

## dockerfile-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/dockerfile-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/dockerfile-validator.md) · Validate, lint, audit, or scan a Dockerfile for security and best practices.

Sections include Dockerfile Validator, Trigger Phrases, Use / Do Not Use, Local Files In This Skill, Deterministic Execution Flow (Required).
Includes examples, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/dockerfile-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/dockerfile-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/dockerfile-validator/SKILL.md)

## fluentbit-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/fluentbit-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/fluentbit-validator.md) · Validate, lint, audit, or check Fluent Bit configs (INPUT, FILTER, OUTPUT, tag routing).

Sections include Fluent Bit Validator, Trigger Phrases, Execution Model, Stage 0: Precheck (Required), Stage 1: Static Validation (Required).
Includes scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/fluentbit-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/fluentbit-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/fluentbit-validator/SKILL.md)

## github-actions-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/github-actions-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/github-actions-validator.md) · Validate, lint, audit, fix GitHub Actions workflows (.github/workflows).

Sections include GitHub Actions Validator, Overview, Trigger Phrases, When to Use This Skill, Required Execution Flow.
Includes examples, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/github-actions-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/github-actions-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/github-actions-validator/SKILL.md)

## gitlab-ci-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/gitlab-ci-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/gitlab-ci-validator.md) · Validate, lint, audit, or fix .gitlab-ci.yml pipelines, stages, and jobs.

Sections include GitLab CI/CD Validator, Trigger Phrases, Setup And Prerequisites (Run First), Ensure validator scripts are executable, Required runtime.
Includes examples, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/gitlab-ci-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/gitlab-ci-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/gitlab-ci-validator/SKILL.md)

## helm-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/helm-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/helm-validator.md) · Validate, lint, audit, check Helm charts — Chart.yaml, templates, values.yaml, CRDs, schemas.

Sections include Helm Chart Validator & Analysis Toolkit, Overview, Trigger Cases, Role Boundaries, Execution Model.
Includes assets, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/helm-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/helm-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/helm-validator/SKILL.md)

## jenkinsfile-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/jenkinsfile-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/jenkinsfile-validator.md) · Validate, lint, audit, or check Jenkinsfiles and shared libraries.

Sections include Jenkinsfile Validator Skill, Trigger Phrases, Scope, Prerequisites, Required tools.
Includes examples, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/jenkinsfile-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/jenkinsfile-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/jenkinsfile-validator/SKILL.md)

## k8s-yaml-generator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/k8s-yaml-generator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-generator.md) · Generate/create/scaffold Kubernetes YAML — Deployment, Service, ConfigMap, Ingress, RBAC, StatefulSet, CRDs.

Sections include Kubernetes YAML Generator, Trigger Guidance, Execution Model, 1) Preflight, 2) Capture Required Inputs.
Includes examples, references.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-generator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-generator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/k8s-yaml-generator/SKILL.md)

## k8s-yaml-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/k8s-yaml-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-validator.md) · Validate, lint, audit, or dry-run Kubernetes manifests (Deployment, Service, ConfigMap, CRD).

Sections include Kubernetes YAML Validator, Overview, Trigger Phrases, When to Use This Skill, Read-Only Boundary (Mandatory).
Includes assets, references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/k8s-yaml-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/k8s-yaml-validator/SKILL.md)

## makefile-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/makefile-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/makefile-validator.md) · Validate, lint, audit, or check Makefiles and .mk files for errors.

Sections include Makefile Validator, Overview, Trigger Guidance, Trigger Phrases, Non-Trigger Examples.
Includes examples, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/makefile-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/makefile-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/makefile-validator/SKILL.md)

## promql-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/promql-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/promql-validator.md) · Validate, lint, audit, or fix PromQL queries and alerting rules; detects anti-patterns.

Sections include How This Skill Works, Workflow, Working Directory Requirement, Step 1: Validate Syntax, Step 2: Check Best Practices.
Includes examples, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/promql-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/promql-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/promql-validator/SKILL.md)

## terraform-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/terraform-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/terraform-validator.md) · Validate, lint, audit, or plan Terraform/.tf/HCL files; runs tflint, checkov, terraform validate.

Sections include Terraform Validator, ⚠️ Critical Requirements Checklist, When to Use This Skill, External Documentation, Validation Workflow.
Includes references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/terraform-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/terraform-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/terraform-validator/SKILL.md)

## terragrunt-validator - akin-ozer/cc-devops-skills `devops-skills-plugin/skills/terragrunt-validator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-devops/terragrunt-validator.md) · Validate, lint, audit, or check Terragrunt .hcl/terragrunt.hcl files, stacks, modules, compliance.

Sections include Terragrunt Validator, Overview, Terragrunt Version Compatibility, CLI Command Migration Reference, Key Changes in 0.93+:.
Includes references, scripts.
Ref `v1.0.0` at `7fe7595e4512`. Included from latest release DevOps skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-devops/terragrunt-validator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-devops/terragrunt-validator/SKILL.md) · [Pinned source](https://github.com/akin-ozer/cc-devops-skills/blob/7fe7595e4512f8ce43dcf956aa5190b96d627dd1/devops-skills-plugin/skills/terragrunt-validator/SKILL.md)

## customer-winback - composio-community/support-skills `customer-winback/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/support-reference/customer-winback.md) · Identify churned or at-risk customers and draft personalized winback emails

Sections include Customer Winback Campaign, Workflow, Step 1: Discover tools, Step 2: Identify at-risk customers, Step 3: Build risk profiles.
Ref `default-branch HEAD` at `b4f842c3cbdc`. Included from customer support skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/support-reference/customer-winback/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/support-reference/customer-winback/SKILL.md) · [Pinned source](https://github.com/composio-community/support-skills/blob/b4f842c3cbdcae0c45771fd996c396aee80dde2e/customer-winback/SKILL.md)

## sla-monitor - composio-community/support-skills `sla-monitor/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/support-reference/sla-monitor.md) · Check SLA compliance across open tickets and flag breaches or at-risk tickets

Sections include SLA Monitor, Workflow, Step 1: Discover tools, Step 2: Define SLA targets, Step 3: Fetch open tickets.
Ref `default-branch HEAD` at `b4f842c3cbdc`. Included from customer support skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/support-reference/sla-monitor/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/support-reference/sla-monitor/SKILL.md) · [Pinned source](https://github.com/composio-community/support-skills/blob/b4f842c3cbdcae0c45771fd996c396aee80dde2e/sla-monitor/SKILL.md)

## ckm:brand - nextlevelbuilder/ui-ux-pro-max-skill `.claude/skills/brand/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/latest-release-creative/ckm-brand.md) · Brand voice, visual identity, messaging frameworks, asset management, brand consistency. Activate for branded content, tone of voice, marketing assets, brand compliance, style guides.

Sections include Brand, When to Use, Quick Start, Brand Sync Workflow, 1. Edit docs/brand-guidelines.md (or use /brand update).
Includes references, scripts.
Ref `v2.5.0` at `07f4ef3ac256`. Included from latest release UI/UX skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/latest-release-creative/ckm-brand/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/latest-release-creative/ckm-brand/SKILL.md) · [Pinned source](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/blob/07f4ef3ac2568c25a3b0c8ef5165a86abc3e56e4/.claude/skills/brand/SKILL.md)

## agentic-actions-auditor - trailofbits/skills `plugins/agentic-actions-auditor/skills/agentic-actions-auditor/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/agentic-actions-auditor.md) · Audits GitHub Actions workflows for security vulnerabilities in AI agent integrations including Claude Code Action, Gemini CLI, OpenAI Codex, and GitHub AI Inference. Detects attack vectors where attacker-controlled input reaches AI agents running in CI/CD pipelines, including env var intermediary patterns, direct expression injection, dangerous sandbox configurations, and wildcard user allowlists. Use when.

Sections include Agentic Actions Auditor, When to Use, When NOT to Use, Rationalizations to Reject, Audit Methodology.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/agentic-actions-auditor/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/agentic-actions-auditor/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/agentic-actions-auditor/skills/agentic-actions-auditor/SKILL.md)

## audit-context-building - trailofbits/skills `plugins/audit-context-building/skills/audit-context-building/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/audit-context-building.md) · Enables ultra-granular, line-by-line code analysis to build deep architectural context before vulnerability or bug finding.

Sections include Deep Context Builder Skill (Ultra-Granular Pure Context Mode), 1. Purpose, 2. When to Use This Skill, 3. How This Skill Behaves, Rationalizations (Do Not Skip).
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/audit-context-building/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/audit-context-building/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/audit-context-building/skills/audit-context-building/SKILL.md)

## algorand-vulnerability-scanner - trailofbits/skills `plugins/building-secure-contracts/skills/algorand-vulnerability-scanner/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/algorand-vulnerability-scanner.md) · Scans Algorand smart contracts for 11 common vulnerabilities including rekeying attacks, unchecked transaction fees, missing field validations, and access control issues. Use when auditing Algorand projects (TEAL/PyTeal).

Sections include Algorand Vulnerability Scanner, 1. Purpose, 2. When to Use This Skill, 3. Platform Detection, File Extensions & Indicators.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/algorand-vulnerability-scanner/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/algorand-vulnerability-scanner/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/algorand-vulnerability-scanner/SKILL.md)

## audit-prep-assistant - trailofbits/skills `plugins/building-secure-contracts/skills/audit-prep-assistant/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/audit-prep-assistant.md) · Prepares codebases for security review using Trail of Bits' checklist. Helps set review goals, runs static analysis tools, increases test coverage, removes dead code, ensures accessibility, and generates documentation (flowcharts, user stories, inline comments).

Sections include Audit Prep Assistant, Purpose, The Preparation Process, Step 1: Set Review Goals, Step 2: Resolve Easy Issues.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/audit-prep-assistant/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/audit-prep-assistant/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/audit-prep-assistant/SKILL.md)

## cairo-vulnerability-scanner - trailofbits/skills `plugins/building-secure-contracts/skills/cairo-vulnerability-scanner/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/cairo-vulnerability-scanner.md) · Scans Cairo/StarkNet smart contracts for 6 critical vulnerabilities including felt252 arithmetic overflow, L1-L2 messaging issues, address conversion problems, and signature replay. Use when auditing StarkNet projects.

Sections include Cairo/StarkNet Vulnerability Scanner, 1. Purpose, 2. When to Use This Skill, 3. Platform Detection, File Extensions & Indicators.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/cairo-vulnerability-scanner/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/cairo-vulnerability-scanner/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/cairo-vulnerability-scanner/SKILL.md)

## secure-workflow-guide - trailofbits/skills `plugins/building-secure-contracts/skills/secure-workflow-guide/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/secure-workflow-guide.md) · Guides through Trail of Bits' 5-step secure development workflow. Runs Slither scans, checks special features (upgradeability/ERC conformance/token integration), generates visual security diagrams, helps document security properties for fuzzing/verification, and reviews manual security areas.

Sections include Secure Workflow Guide, Purpose, The 5-Step Workflow, Step 1: Check for Known Security Issues, Step 2: Check Special Features.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/secure-workflow-guide/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/secure-workflow-guide/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/secure-workflow-guide/SKILL.md)

## solana-vulnerability-scanner - trailofbits/skills `plugins/building-secure-contracts/skills/solana-vulnerability-scanner/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/solana-vulnerability-scanner.md) · Scans Solana programs for 6 critical vulnerabilities including arbitrary CPI, improper PDA validation, missing signer/ownership checks, and sysvar spoofing. Use when auditing Solana/Anchor programs.

Sections include Solana Vulnerability Scanner, 1. Purpose, 2. When to Use This Skill, 3. Platform Detection, File Extensions & Indicators.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/solana-vulnerability-scanner/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/solana-vulnerability-scanner/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/solana-vulnerability-scanner/SKILL.md)

## substrate-vulnerability-scanner - trailofbits/skills `plugins/building-secure-contracts/skills/substrate-vulnerability-scanner/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/substrate-vulnerability-scanner.md) · Scans Substrate/Polkadot pallets for 7 critical vulnerabilities including arithmetic overflow, panic DoS, incorrect weights, and bad origin checks. Use when auditing Substrate runtimes or FRAME pallets.

Sections include Substrate Vulnerability Scanner, 1. Purpose, 2. When to Use This Skill, 3. Platform Detection, File Extensions & Indicators.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/substrate-vulnerability-scanner/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/substrate-vulnerability-scanner/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/substrate-vulnerability-scanner/SKILL.md)

## ton-vulnerability-scanner - trailofbits/skills `plugins/building-secure-contracts/skills/ton-vulnerability-scanner/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/ton-vulnerability-scanner.md) · Scans TON (The Open Network) smart contracts for 3 critical vulnerabilities including integer-as-boolean misuse, fake Jetton contracts, and forward TON without gas checks. Use when auditing FunC contracts.

Sections include TON Vulnerability Scanner, 1. Purpose, 2. When to Use This Skill, 3. Platform Detection, File Extensions & Indicators.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/ton-vulnerability-scanner/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/ton-vulnerability-scanner/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/building-secure-contracts/skills/ton-vulnerability-scanner/SKILL.md)

## burpsuite-project-parser - trailofbits/skills `plugins/burpsuite-project-parser/skills/burpsuite-project-parser/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/burpsuite-project-parser.md) · Searches and explores Burp Suite project files (.burp) from the command line. Use when searching response headers or bodies with regex patterns, extracting security audit findings, dumping proxy history or site map data, or analyzing HTTP traffic captured in a Burp project.

Sections include Burp Project Parser, When to Use, Prerequisites, Quick Reference, Sub-Component Filters (USE THESE).
Includes scripts.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/burpsuite-project-parser/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/burpsuite-project-parser/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/burpsuite-project-parser/skills/burpsuite-project-parser/SKILL.md)

## constant-time-analysis - trailofbits/skills `plugins/constant-time-analysis/skills/constant-time-analysis/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/constant-time-analysis.md) · Detects timing side-channel vulnerabilities in cryptographic code. Use when implementing or reviewing crypto code, encountering division on secrets, secret-dependent branches, or constant-time programming questions in C, C++, Go, Rust, Swift, Java, Kotlin, C#, PHP, JavaScript, TypeScript, Python, or Ruby.

Sections include Constant-Time Analysis, When to Use, When NOT to Use, Language Selection, Quick Start.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/constant-time-analysis/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/constant-time-analysis/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/constant-time-analysis/skills/constant-time-analysis/SKILL.md)

## differential-review - trailofbits/skills `plugins/differential-review/skills/differential-review/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/differential-review.md) · Performs security-focused differential review of code changes (PRs, commits, diffs). Adapts analysis depth to codebase size, uses git history for context, calculates blast radius, checks test coverage, and generates comprehensive markdown reports. Automatically detects and prevents security regressions.

Sections include Differential Security Review, Core Principles, Rationalizations (Do Not Skip), Quick Reference, Codebase Size Strategy.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/differential-review/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/differential-review/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/differential-review/skills/differential-review/SKILL.md)

## entry-point-analyzer - trailofbits/skills `plugins/entry-point-analyzer/skills/entry-point-analyzer/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/entry-point-analyzer.md) · Analyzes smart contract codebases to identify state-changing entry points for security auditing. Detects externally callable functions that modify state, categorizes them by access level (public, admin, role-restricted, contract-only), and generates structured audit reports. Excludes view/pure/read-only functions. Use when auditing smart contracts (Solidity, Vyper, Solana/Rust, Move, TON, CosmWasm) or when asked to.

Sections include Entry Point Analyzer, When to Use, When NOT to Use, Scope: State-Changing Functions Only, Workflow.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/entry-point-analyzer/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/entry-point-analyzer/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/entry-point-analyzer/skills/entry-point-analyzer/SKILL.md)

## fp-check - trailofbits/skills `plugins/fp-check/skills/fp-check/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/fp-check.md) · Systematically verifies suspected security bugs to eliminate false positives. Produces TRUE POSITIVE or FALSE POSITIVE verdicts with documented evidence for each bug.

Sections include False Positive Check, When to Use, When NOT to Use, Rationalizations to Reject, Step 0: Understand the Claim and Context.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/fp-check/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/fp-check/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/fp-check/skills/fp-check/SKILL.md)

## insecure-defaults - trailofbits/skills `plugins/insecure-defaults/skills/insecure-defaults/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/insecure-defaults.md) · Detects fail-open insecure defaults (hardcoded secrets, weak auth, permissive security) that allow apps to run insecurely in production. Use when auditing security, reviewing config management, or analyzing environment variable handling.

Sections include Insecure Defaults Detection, When to Use, When NOT to Use, Rationalizations to Reject, Workflow.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/insecure-defaults/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/insecure-defaults/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/insecure-defaults/skills/insecure-defaults/SKILL.md)

## seatbelt-sandboxer - trailofbits/skills `plugins/seatbelt-sandboxer/skills/seatbelt-sandboxer/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/seatbelt-sandboxer.md) · Generates minimal macOS Seatbelt sandbox configurations. Use when sandboxing, isolating, or restricting macOS applications with allowlist-based profiles.

Sections include macOS Seatbelt Sandbox Profiling, When to Use, When NOT to Use, Profiling Methodology, Step 1: Identify Application Requirements.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/seatbelt-sandboxer/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/seatbelt-sandboxer/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/seatbelt-sandboxer/skills/seatbelt-sandboxer/SKILL.md)

## semgrep-rule-creator - trailofbits/skills `plugins/semgrep-rule-creator/skills/semgrep-rule-creator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/semgrep-rule-creator.md) · Creates custom Semgrep rules for detecting security vulnerabilities, bug patterns, and code patterns. Use when writing Semgrep rules or building custom static analysis detections.

Sections include Semgrep Rule Creator, When to Use, When NOT to Use, Rationalizations to Reject, Anti-Patterns.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/semgrep-rule-creator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/semgrep-rule-creator/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/semgrep-rule-creator/skills/semgrep-rule-creator/SKILL.md)

## semgrep-rule-variant-creator - trailofbits/skills `plugins/semgrep-rule-variant-creator/skills/semgrep-rule-variant-creator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/semgrep-rule-variant-creator.md) · Creates language variants of existing Semgrep rules. Use when porting a Semgrep rule to specified target languages. Takes an existing rule and target languages as input, produces independent rule+test directories for each language.

Sections include Semgrep Rule Variant Creator, When to Use, When NOT to Use, Input Specification, Output Specification.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/semgrep-rule-variant-creator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/semgrep-rule-variant-creator/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/semgrep-rule-variant-creator/skills/semgrep-rule-variant-creator/SKILL.md)

## sharp-edges - trailofbits/skills `plugins/sharp-edges/skills/sharp-edges/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/sharp-edges.md) · Identifies error-prone APIs, dangerous configurations, and footgun designs that enable security mistakes. Use when reviewing API designs, configuration schemas, cryptographic library ergonomics, or evaluating whether code follows 'secure by default' and 'pit of success' principles. Triggers: footgun, misuse-resistant, secure defaults, API usability, dangerous configuration.

Sections include Sharp Edges Analysis, When to Use, When NOT to Use, Core Principle, Rationalizations to Reject.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/sharp-edges/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/sharp-edges/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/sharp-edges/skills/sharp-edges/SKILL.md)

## spec-to-code-compliance - trailofbits/skills `plugins/spec-to-code-compliance/skills/spec-to-code-compliance/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/spec-to-code-compliance.md) · Verifies code implements exactly what documentation specifies for blockchain audits. Use when comparing code against whitepapers, finding gaps between specs and implementation, or performing compliance checks for protocol implementations.

Sections include When to Use, When NOT to Use, Spec-to-Code Compliance Checker Skill, GLOBAL RULES, Rationalizations (Do Not Skip).
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/spec-to-code-compliance/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/spec-to-code-compliance/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/spec-to-code-compliance/skills/spec-to-code-compliance/SKILL.md)

## codeql - trailofbits/skills `plugins/static-analysis/skills/codeql/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/codeql.md) · Scans a codebase for security vulnerabilities using CodeQL's interprocedural data flow and taint tracking analysis. Triggers on "run codeql", "codeql scan", "codeql analysis", "build codeql database", or "find vulnerabilities with codeql". Supports "run all" (security-and-quality + security-experimental suites) and "important only" (high-precision security findings) scan modes. Also handles creating data extension.

Sections include CodeQL Analysis, Essential Principles, Output Directory, Resolve output directory, Database Discovery.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/codeql/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/codeql/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/static-analysis/skills/codeql/SKILL.md)

## sarif-parsing - trailofbits/skills `plugins/static-analysis/skills/sarif-parsing/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/sarif-parsing.md) · Parses and processes SARIF files from static analysis tools like CodeQL, Semgrep, or other scanners. Triggers on "parse sarif", "read scan results", "aggregate findings", "deduplicate alerts", or "process sarif output". Handles filtering, deduplication, format conversion, and CI/CD integration of SARIF data. Does NOT run scans — use the Semgrep or CodeQL skills for that.

Sections include SARIF Parsing Best Practices, When to Use, When NOT to Use, SARIF Structure Overview, Why Fingerprinting Matters.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/sarif-parsing/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/sarif-parsing/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/static-analysis/skills/sarif-parsing/SKILL.md)

## semgrep - trailofbits/skills `plugins/static-analysis/skills/semgrep/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/semgrep.md) · Run Semgrep static analysis scan on a codebase using single-session review passes. Supports two scan modes — "run all" (full ruleset coverage) and "important only" (high-confidence security vulnerabilities). Automatically detects and uses Semgrep Pro for cross-file taint analysis when available. Use when asked to scan code for vulnerabilities, run a security audit with Semgrep, find bugs, or perform static.

Sections include Semgrep Security Scan, Essential Principles, When to Use, When NOT to Use, Output Directory.
Includes references, scripts.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/semgrep/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/semgrep/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/static-analysis/skills/semgrep/SKILL.md)

## supply-chain-risk-auditor - trailofbits/skills `plugins/supply-chain-risk-auditor/skills/supply-chain-risk-auditor/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/supply-chain-risk-auditor.md) · Identifies dependencies at heightened risk of exploitation or takeover. Use when assessing supply chain attack surface, evaluating dependency health, or scoping security engagements.

Sections include Supply Chain Risk Auditor, When to Use, When NOT to Use, Purpose, Risk Criteria.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/supply-chain-risk-auditor/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/supply-chain-risk-auditor/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/supply-chain-risk-auditor/skills/supply-chain-risk-auditor/SKILL.md)

## cargo-fuzz - trailofbits/skills `plugins/testing-handbook-skills/skills/cargo-fuzz/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/cargo-fuzz.md) · Cargo-fuzz is the de facto fuzzing tool for Rust projects using Cargo. Use for fuzzing Rust code with libFuzzer backend.

Sections include cargo-fuzz, When to Use, Quick Start, ![no_main], Edit fuzz/fuzz_targets/fuzz_target_1.rs with your harness.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/cargo-fuzz/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/cargo-fuzz/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/testing-handbook-skills/skills/cargo-fuzz/SKILL.md)

## harness-writing - trailofbits/skills `plugins/testing-handbook-skills/skills/harness-writing/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/harness-writing.md) · Techniques for writing effective fuzzing harnesses across languages. Use when creating new fuzz targets or improving existing harness code.

Sections include Writing Fuzzing Harnesses, Overview, Key Concepts, When to Apply, Quick Reference.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/harness-writing/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/harness-writing/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/testing-handbook-skills/skills/harness-writing/SKILL.md)

## ossfuzz - trailofbits/skills `plugins/testing-handbook-skills/skills/ossfuzz/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/ossfuzz.md) · OSS-Fuzz provides free continuous fuzzing for open source projects. Use when setting up continuous fuzzing infrastructure or enrolling projects.

Sections include OSS-Fuzz, Overview, Key Concepts, When to Apply, Quick Reference.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/ossfuzz/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/ossfuzz/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/testing-handbook-skills/skills/ossfuzz/SKILL.md)

## testing-handbook-generator - trailofbits/skills `plugins/testing-handbook-skills/skills/testing-handbook-generator/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/testing-handbook-generator.md) · Meta-skill that analyzes the Trail of Bits Testing Handbook (appsec.guide) and generates Claude Code skills for security testing tools and techniques. Use when creating new skills based on handbook content.

Sections include Testing Handbook Skill Generator, When to Use, Handbook Location, Workflow Overview, Scope Restrictions.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/testing-handbook-generator/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/testing-handbook-generator/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/testing-handbook-skills/skills/testing-handbook-generator/SKILL.md)

## audit-augmentation - trailofbits/skills `plugins/trailmark/skills/audit-augmentation/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/audit-augmentation.md) · Augments Trailmark code graphs with external audit findings from SARIF static analysis results and weAudit annotation files. Maps findings to graph nodes by file and line overlap, creates severity-based subgraphs, and enables cross-referencing findings with pre-analysis data (blast radius, taint, etc.). Use when projecting SARIF results onto a code graph, overlaying weAudit annotations, cross-referencing Semgrep or.

Sections include Audit Augmentation, When to Use, When NOT to Use, Rationalizations to Reject, Installation.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/audit-augmentation/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/audit-augmentation/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/trailmark/skills/audit-augmentation/SKILL.md)

## graph-evolution - trailofbits/skills `plugins/trailmark/skills/graph-evolution/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/graph-evolution.md) · Compares Trailmark code graphs at two source code snapshots (git commits, tags, or directories) to surface security-relevant structural changes. Detects new attack paths, complexity shifts, blast radius growth, taint propagation changes, and privilege boundary modifications that text diffs miss. Use when comparing code between commits or tags, analyzing structural evolution, detecting attack surface growth,.

Sections include Graph Evolution, When to Use, When NOT to Use, Rationalizations to Reject, Prerequisites.
Includes references, scripts.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/graph-evolution/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/graph-evolution/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/trailmark/skills/graph-evolution/SKILL.md)

## mermaid-to-proverif - trailofbits/skills `plugins/trailmark/skills/mermaid-to-proverif/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/mermaid-to-proverif.md) · Translates Mermaid sequenceDiagrams describing cryptographic protocols into ProVerif formal verification models (.pv files). Use when generating a ProVerif model, formally verifying a protocol, converting a Mermaid diagram to ProVerif, verifying protocol security properties (secrecy, authentication, forward secrecy), checking for replay attacks, or producing a .pv file from a sequence diagram.

Sections include Mermaid to ProVerif, When to Use, When NOT to Use, Rationalizations to Reject, Workflow.
Includes examples, references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/mermaid-to-proverif/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/mermaid-to-proverif/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/trailmark/skills/mermaid-to-proverif/SKILL.md)

## trailmark - trailofbits/skills `plugins/trailmark/skills/trailmark/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/trailmark.md) · Builds and queries multi-language source code graphs for security analysis. Includes pre-analysis passes for blast radius, taint propagation, privilege boundaries, and entry point enumeration. Use when analyzing call paths, mapping attack surface, finding complexity hotspots, enumerating entry points, tracing taint propagation, measuring blast radius, or building a code graph for audit prioritization. Supports 16.

Sections include Trailmark, When to Use, When NOT to Use, Rationalizations to Reject, Installation.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/trailmark/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/trailmark/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/trailmark/skills/trailmark/SKILL.md)

## variant-analysis - trailofbits/skills `plugins/variant-analysis/skills/variant-analysis/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/variant-analysis.md) · Find similar vulnerabilities and bugs across codebases using pattern-based analysis. Use when hunting bug variants, building CodeQL/Semgrep queries, analyzing security vulnerabilities, or performing systematic code audits after finding an initial issue.

Sections include Variant Analysis, When to Use, When NOT to Use, The Five-Step Process, Step 1: Understand the Original Issue.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/variant-analysis/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/variant-analysis/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/variant-analysis/skills/variant-analysis/SKILL.md)

## yara-rule-authoring - trailofbits/skills `plugins/yara-authoring/skills/yara-rule-authoring/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/yara-rule-authoring.md) · Guides authoring of high-quality YARA-X detection rules for malware identification. Use when writing, reviewing, or optimizing YARA rules. Covers naming conventions, string selection, performance optimization, migration from legacy YARA, and false positive reduction. Triggers on: YARA, YARA-X, malware detection, threat hunting, IOC, signature, crx module, dex module.

Sections include YARA-X Rule Authoring, Core Principles, When to Use, When NOT to Use, YARA-X Overview.
Includes examples, references, scripts.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/yara-rule-authoring/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/yara-rule-authoring/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/yara-authoring/skills/yara-rule-authoring/SKILL.md)

## zeroize-audit - trailofbits/skills `plugins/zeroize-audit/skills/zeroize-audit/SKILL.md`

[Skill guide](../skills/by-category/security-compliance-risk/security-reference/zeroize-audit.md) · Detects missing zeroization of sensitive data in source code and identifies zeroization removed by compiler optimizations, with assembly-level analysis, and control-flow verification. Use for auditing C/C++/Rust code handling secrets, keys, passwords, or other sensitive data.

Sections include zeroize-audit — Claude Skill, When to Use, When NOT to Use, Purpose, Scope.
Includes references.
Ref `default-branch HEAD` at `e8cc5baf9329`. Included from security and audit skills with explicit GitHub provenance.

[Agent-ready instructions](../../../included/agent-ready/by-category/security-compliance-risk/security-reference/zeroize-audit/SKILL.md) · [Source mirror](../../../included/skills/by-category/security-compliance-risk/security-reference/zeroize-audit/SKILL.md) · [Pinned source](https://github.com/trailofbits/skills/blob/e8cc5baf9329ccb491bfa200e82eacbac83b1ead/plugins/zeroize-audit/skills/zeroize-audit/SKILL.md)
