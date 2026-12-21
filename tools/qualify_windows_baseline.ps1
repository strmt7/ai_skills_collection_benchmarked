#Requires -Version 7.0
# Run the same anonymous, model-free baseline controls locally and on the hosted worker.
[CmdletBinding()]
param([switch] $Hosted)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$PSNativeCommandUseErrorActionPreference = $false
if ($Hosted) {
  if ($env:RUNNER_OS -cne 'Windows' -or $env:RUNNER_ARCH -cne 'X64') {
    throw 'Windows x64 is required'
  }
} elseif (!$IsWindows -or [Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture -ne 'X64' -or
          [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
  throw 'Use an x64 PowerShell 7 process on Windows x64.'
}
# PowerShell member access ignores case and ConvertFrom-Json keeps the
# last duplicate. Check decoded names before any fields can be lost.
function Assert-UniqueFields([Text.Json.JsonElement] $node) {
  if ($node.ValueKind -eq [Text.Json.JsonValueKind]::Object) {
    $names = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    foreach ($field in $node.EnumerateObject()) {
      if (!$names.Add($field.Name)) { throw 'Ambiguous evidence field' }
      Assert-UniqueFields $field.Value
    }
  } elseif ($node.ValueKind -eq [Text.Json.JsonValueKind]::Array) {
    foreach ($item in $node.EnumerateArray()) { Assert-UniqueFields $item }
  }
}
function Read-EvidenceObject($lines) {
  $document = $null
  try {
    $json = $lines -join "`n"
    $document = [Text.Json.JsonDocument]::Parse($json)
    Assert-UniqueFields $document.RootElement
    $value = ConvertFrom-Json -InputObject $json -NoEnumerate -AsHashtable
  } catch { throw 'Malformed anonymous evidence' }
  finally { if ($null -ne $document) { $document.Dispose() } }
  if ($value -isnot [System.Collections.IDictionary]) { throw 'Expected a JSON object' }
  return $value
}
function Assert-AnonymousEvidence($record) {
  if ($record.ok -isnot [bool] -or $record.complete_trial_boundary_qualified -isnot [bool] -or
      $record.complete_trial_boundary_qualified -or $record.model_inferences -isnot [long] -or
      $record.model_inferences -ne 0 -or $record.cli_sha256 -isnot [string] -or
      $record.cli_sha256 -cne $pin.files[$pin.executable].sha256) {
    throw 'Invalid anonymous client evidence'
  }
}
function Get-ContextFailures($checks) {
  # Only emit locally declared labels. A report key can contain arbitrary private text.
  $known = @(
    'declared_specification', 'explicit_git_initialization', 'git_identity_unchanged'
    foreach ($condition in 'positive', 'baseline', 'intervention', 'profile-skill-present', 'profile-skill-disabled') {
      foreach ($stage in 'transport', 'process', 'markers') { "${condition}_$stage" }
    }
    'matched_prefix', 'matched_request_options', 'profile_skill_fixture'
    'profile_skill_addition', 'matched_disabled_profile_context', 'declared_intervention_only'
    'host_countercontrol', 'host_shell_countercontrol', 'native_command', 'native_cleanup', 'model_free_methods'
    'declared_probe', 'declared_command_only', 'sources_unchanged'
  )
  $failed = [Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
  foreach ($entry in $checks.GetEnumerator()) {
    if ($entry.Value -isnot [bool]) { throw 'Invalid context control' }
    if (!$entry.Value) { [void]$failed.Add($entry.Key) }
  }
  foreach ($label in $known) {
    if ($failed.Remove($label)) { $label }
  }
  foreach ($unused in $failed) { 'unclassified' }
}
function Get-NativeDiagnostic($context) {
  $name = 'native-command/observations.json'
  $bytes = [IO.File]::ReadAllBytes((Join-Path $output $name))
  $hash = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData($bytes)).ToLowerInvariant()
  $expected = $context.evidence_sha256[$name]
  if ($expected -isnot [string] -or $hash -cne $expected) { throw 'Native observation changed' }
  $observation = Read-EvidenceObject ([Text.Encoding]::UTF8.GetString($bytes))
  $reply = $observation['command']
  if ($reply -isnot [System.Collections.IDictionary] -or
      $reply['id'] -isnot [long] -or $reply['id'] -ne 2 -or
      $reply.Contains('error') -eq $reply.Contains('result')) {
    throw 'Invalid native command envelope'
  }
  if ($reply.Contains('error')) {
    $failure = $reply['error']
    if ($failure -isnot [System.Collections.IDictionary] -or
        $failure['code'] -isnot [long] -or $failure['message'] -isnot [string]) {
      throw 'Invalid native command error'
    }
    # Emit only fixed categories. Messages and data can contain private paths.
    $category = switch -Regex ($failure['message']) {
      '\(os error 5\)|access is denied' { 'access denied'; break }
      '\(os error (2|3)\)' { 'missing file or path'; break }
      '\(os error 206\)' { 'path length'; break }
      'timed out|timeout' { 'timeout'; break }
      'sandbox' { 'sandbox setup'; break }
      default {
        switch ($failure['code']) {
          -32601 { 'unknown method' }
          -32602 { 'invalid parameters' }
          -32603 {
            # Pinned client prefixes distinguish where an internal error originated.
            switch -CaseSensitive -Regex ($failure['message']) {
              '^local environment is not configured$' { 'local environment unavailable'; break }
              '^failed to start managed network proxy: ' { 'managed proxy startup'; break }
              '^failed to spawn command: ' { 'process launch'; break }
              '^exec failed: native MXC is unavailable on this Windows build$' { 'MXC unavailable'; break }
              '^exec failed: unsupported operation: native MXC is unavailable on this executor$' {
                'MXC unavailable on executor'; break
              }
              '^exec failed: unsupported operation: managed networking requires an executor-local proxy$' {
                'executor proxy unavailable'; break
              }
              '^exec failed: unsupported operation: ' { 'unsupported operation'; break }
              '^exec failed: ' { 'command preparation or execution'; break }
              default { 'internal error' }
            }
          }
          default { 'unclassified' }
        }
      }
    }
    return "Native command RPC failure ($category)"
  }
  if ($reply['result'] -isnot [System.Collections.IDictionary]) { throw 'Invalid native command result' }
  $code = $reply['result']['exitCode']
  if ($code -isnot [long] -or $code -lt [int]::MinValue -or $code -gt [uint32]::MaxValue) {
    throw 'Invalid native command status'
  }
  return 'Native command exit 0x{0:X8}' -f ($code -band 4294967295L)
}

Push-Location -LiteralPath (Split-Path -Parent $PSScriptRoot)
try {
  $output = Join-Path $PWD ".venv/baseline-$([guid]::NewGuid().ToString('N'))"
  $screening = ./dev.ps1 python tools/check_native_trial_readiness.py --check-worker --summary
  $screenStatus = $LASTEXITCODE
  $worker = Read-EvidenceObject $screening
  if ($worker.schema_version -isnot [long] -or $worker.schema_version -ne 1 -or
      $worker.scope -isnot [string] -or $worker.scope -cne 'windows_worker_prerequisites' -or
      $worker.status -isnot [string] -or $worker.model_inferences -isnot [long] -or
      $worker.model_inferences -ne 0 -or $worker.eligible -isnot [bool] -or $worker.eligible -or
      $worker.checks -isnot [System.Collections.IDictionary] -or $worker.checks.psbase.Count -ne 2) {
    throw 'Invalid worker screening evidence'
  }
  $shared = $worker.checks['shared_skills']
  $platform = $worker.checks['process_container_api']
  $states = @('clear', 'ineligible', 'harness_error')
  if ($shared -isnot [string] -or $shared -cnotin $states -or
      $platform -isnot [string] -or $platform -cnotin $states) {
    throw 'Invalid worker check'
  }
  # A failed probe takes precedence over a known unmet prerequisite.
  $expected = [Math]::Max([array]::IndexOf($states, $shared), [array]::IndexOf($states, $platform))
  if ($screenStatus -ne $expected -or $worker.status -cne $states[$expected]) {
    throw 'Inconsistent worker screening evidence'
  }
  if ($expected) {
    $reasons = @(
      if ($shared -ceq 'ineligible') { 'Shared skills detected. Leave existing skills intact and use a clean profile.' }
      if ($shared -ceq 'harness_error') { 'Shared skills probe failed.' }
      if ($platform -ceq 'ineligible') { 'Process container API unavailable. Use a compatible Windows worker.' }
      if ($platform -ceq 'harness_error') { 'Process container API probe failed.' }
      'CLI setup and qualification were not run.'
    )
    Write-Host ($reasons -join ' ')
    if ($Hosted) { $reasons -join "`n`n" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY }
    if ($expected -eq 1) { exit 3 }
    throw 'Worker screening failed'
  }
  if ($Hosted) {
    $cache = Join-Path $env:RUNNER_TEMP 'baseline-tools'
    $runtime = ./dev.ps1 --cache-root $cache codex
  } else {
    $runtime = ./dev.ps1 codex
  }
  if ($LASTEXITCODE) { throw 'CLI setup failed' }
  $cli = Read-EvidenceObject $runtime
  $pin = Get-Content toolchains/bootstrap/codex.json -Raw | ConvertFrom-Json -AsHashtable
  if ($cli.ready -isnot [bool] -or !$cli.ready -or
      $cli.version -isnot [string] -or $cli.version -cne $pin.version) {
    throw 'Unexpected CLI version or readiness'
  }
  $lookup = 'import json,os,sys; print(json.dumps([sys._base_executable,sys.base_prefix,os.environ["AI_SKILLS_GIT"]]))'
  $paths = ./dev.ps1 python -c $lookup
  if ($LASTEXITCODE) { throw 'Runtime lookup failed' }
  try { $python, $pythonRoot, $git = $paths | ConvertFrom-Json }
  catch { throw 'Malformed runtime lookup' }
  function Assert-Discovery($report, $status) {
    Assert-AnonymousEvidence $report
    if ($report.mode -isnot [string] -or $report.empty_discovery_required -isnot [bool] -or
        !$report.empty_discovery_required -or
        $report.controller_sha256 -isnot [string] -or $report.controller_sha256 -cne $controllerHash -or
        $report.initial_discovery_empty -isnot [bool] -or $report.observed_fixture_entrypoints -isnot [long] -or
        $report.observed_fixture_entrypoints -ne 3 -or $report.discovered_outside_watched_trees -isnot [long] -or
        $report.discovered_outside_watched_trees -lt 0) {
      throw 'Invalid discovery evidence'
    }
    $scope = $report.outside_by_scope
    $total = $report.discovered_outside_watched_trees
    $enabled = $report.outside_enabled_before_controls
    if ($scope -isnot [System.Collections.IDictionary] -or $scope.Count -ne 2 -or
        $scope.user -isnot [long] -or $scope.repo -isnot [long] -or
        $scope.user -lt 0 -or $scope.repo -lt 0 -or $scope.user -gt $total -or
        $scope.repo -ne ($total - $scope.user) -or
        $enabled -isnot [long] -or $enabled -lt 0 -or $enabled -gt $total) {
      throw 'Inconsistent outside skill counts'
    }
    # Disabled entries still invalidate the baseline.
    $empty = $total -eq 0
    if ($empty -ne $report.initial_discovery_empty -or $empty -ne $report.ok -or $empty -ne ($status -eq 0)) {
      throw 'Inconsistent discovery evidence'
    }
  }
  $controllerHash = (Get-FileHash tools/qualify_skill_inventory.py).Hash.ToLowerInvariant()
  $early = ./dev.ps1 python tools/qualify_skill_inventory.py --preflight $cli.cli $python $git --json
  $earlyStatus = $LASTEXITCODE
  if ($earlyStatus -notin 0,3) { throw 'Worker discovery preflight failed' }
  $initial = Read-EvidenceObject $early
  Assert-Discovery $initial $earlyStatus
  if ($initial.mode -cne 'preflight' -or $initial.prompt_requests -isnot [long] -or
      $initial.prompt_requests -ne 0 -or $initial.Contains('context_sha256') -or
      $initial.Contains('matched_requests') -or $initial.Contains('distinct_sessions')) {
    throw 'Invalid preflight evidence'
  }
  if (!$initial.ok) { throw 'Outside skills detected before context capture' }
  Write-Host 'Preflight verified three temporary guides and an empty starting inventory. No prompts sent.'
  $capture = ./dev.ps1 python tools/qualify_trial_context.py --cli $cli.cli --python $python --git $git `
    --readable-root $cli.readable_root --readable-root $pythonRoot --output $output --json
  $captureStatus = $LASTEXITCODE
  if ($captureStatus -notin 0,1) { throw 'Anonymous context capture failed' }
  $context = Read-EvidenceObject $capture
  Assert-AnonymousEvidence $context
  if ($context.checks -isnot [System.Collections.IDictionary] -or
      $context.checks.native_command -isnot [bool]) { throw 'Missing context controls' }
  $failures = @(Get-ContextFailures $context.checks)
  $failed = $failures.Count
  if ($context.ok -ne ($failed -eq 0) -or $context.ok -ne ($captureStatus -eq 0)) {
    throw 'Contradictory context controls'
  }
  if ($failed) {
    $summary = @("## Windows baseline stopped", "Failed context checks $failed. Request qualification was not run.")
    $summary += "Failed controls include $($failures -join ', ')"
    if (!$context.checks.native_command) { $summary += Get-NativeDiagnostic $context }
    Write-Host ($summary[1..($summary.Count - 1)] -join " ")
    if ($Hosted) { $summary -join "`n`n" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY }
    throw 'Anonymous context controls failed'
  }
  $screen = ./dev.ps1 python tools/qualify_skill_inventory.py --qualification $output --require-empty --json
  $status = $LASTEXITCODE
  if ($status -notin 0,3) { throw 'Anonymous inventory or request controls failed' }
  $report = Read-EvidenceObject $screen
  $contextHash = (Get-FileHash (Join-Path $output 'qualification.json')).Hash.ToLowerInvariant()
  Assert-Discovery $report $status
  if ($report.context_sha256 -isnot [string] -or $report.context_sha256 -cne $contextHash) {
    throw 'Unexpected context digest'
  }
  $scope = $report.outside_by_scope
  $total = $report.discovered_outside_watched_trees
  $enabled = $report.outside_enabled_before_controls
  $empty = $report.initial_discovery_empty
  if (!$empty) {
    if ($report.mode -cne 'discovery' -or $report.prompt_requests -isnot [long] -or
        $report.prompt_requests -ne 0 -or $report.Contains('matched_requests') -or
        $report.Contains('distinct_sessions')) {
      throw 'Outside skills must stop request controls'
    }
    $result = 'Request controls skipped because outside skills were present.'
  } else {
    if ($report.mode -cne 'requests' -or $report.Contains('prompt_requests')) {
      throw 'Missing isolated request controls'
    }
    $counts = @{
      initial_names=3; updated_names=4; protected_fixture_entrypoints=3
      outside_enabled_with_controls=0; transient_changes_rejected=4; distinct_sessions=19
    }
    foreach ($key in $counts.Keys) {
      if ($report[$key] -isnot [long] -or $report[$key] -ne $counts[$key]) {
        throw 'Invalid request control counts'
      }
    }
    $instructions = @('AGENTS.md','AGENTS.override.md')
    $controls = @{
      drift_rejected_before_launch=@('relocated','added')
      matched_requests=@('startup','empty','baseline','intervention','replacement','refrozen','restored')
      global_changes_rejected=$instructions
      project_changes_rejected=$instructions
      suppressed_project_changes_rejected=$instructions
    }
    foreach ($key in $controls.Keys) {
      $actual = $report[$key]
      $expected = $controls[$key]
      if ($actual -isnot [array] -or $actual.Count -ne $expected.Count) { throw 'Missing request controls' }
      for ($i=0; $i -lt $expected.Count; $i++) {
        if ($actual[$i] -isnot [string] -or $actual[$i] -cne $expected[$i]) { throw 'Unexpected request control' }
      }
    }
    $result = 'Verified seven matched requests across 19 scripted sessions including drift controls.'
  }
  $summary = @(
    "## Windows baseline discovery"
    if ($Hosted) { "Commit $env:GITHUB_SHA" }
    "Codex $($cli.version) on Windows x64"
    "CLI SHA-256 $($report.cli_sha256)"
    "Context SHA-256 $($report.context_sha256)"
    "Controller SHA-256 $($report.controller_sha256)"
    "Outside entries $total (user $($scope.user), repo $($scope.repo), enabled $enabled)"
    "Temporary guides verified $($report.observed_fixture_entrypoints)"
    $result
    "No model calls. Signed-in trial eligibility remains unverified."
  )
  if ($Hosted) {
    $summary -join "`n`n" | Add-Content -LiteralPath $env:GITHUB_STEP_SUMMARY
  } else {
    Write-Host ($summary -join "`n")
    Write-Host "Private evidence directory under .venv: $(Split-Path -Leaf $output)"
  }
  if (!$empty) { throw 'Outside skills invalidate the baseline' }
} finally {
  Pop-Location
}
