$pin = Get-Content toolchains/bootstrap/codex.json -Raw | ConvertFrom-Json -AsHashtable
$cli = $pin.files[$pin.executable].sha256
if ($args.Count -gt 1 -and $args[1] -eq 'tools/check_native_trial_readiness.py') {
    if (($args -join ' ') -cne 'python tools/check_native_trial_readiness.py --check-worker --summary') {
        throw 'Unexpected shared skills check'
    }
    New-Item -ItemType File -Path "screened-$env:CASE" | Out-Null
    $screen = @{status='clear'; schema_version=1; eligible=$false; model_inferences=0; scope='windows_worker_prerequisites'; checks=@{shared_skills='clear';process_container_api='clear'}}
    $status = 0
    switch ($env:CASE) {
        'platform' { $screen.checks.process_container_api='ineligible'; $screen.status='ineligible'; $status=1 }
        'both' { $screen.checks.process_container_api='ineligible'; $screen.checks.shared_skills='ineligible'; $screen.status='ineligible'; $status=1 }
        'unknown' { $screen.checks.process_container_api='private-host' }
        'missing' { $screen.checks.Remove('process_container_api') }
        'hidden' { $screen.checks.process_container_api='ineligible' }
        'mixed' { $screen.checks.process_container_api='harness_error'; $screen.checks.shared_skills='ineligible'; $screen.status='harness_error'; $status=2 }
        'shared' { $screen.checks.shared_skills='ineligible'; $screen.status='ineligible'; $status=1 }
        'shared-error' { $screen.checks.shared_skills='harness_error'; $screen.status='harness_error'; $status=2 }
        'shared-stale' { $status=1 }
        'shared-invalid' { $screen.model_inferences='0' }
    }
    $screen | ConvertTo-Json -Depth 4
    exit $status
}
if ($args[-1] -eq 'codex') {
    New-Item -ItemType File -Path client -Force | Out-Null
    $ready = if ($env:CASE -eq 'text-ready') { 'false' } else { $true }
    @{ready=$ready; version=$pin.version; cli='cli'; readable_root='runtime'} | ConvertTo-Json
    exit 0
}
if ($args[1] -eq '-c') {
    '["python","root","git"]'
    exit 0
}
if ($args[1] -eq 'tools/qualify_skill_inventory.py' -and $args -contains '--preflight') {
    if (($args -join ' ') -cne 'python tools/qualify_skill_inventory.py --preflight cli python git --json') {
        throw 'Unexpected preflight arguments'
    }
    New-Item -ItemType File -Path "early-$env:CASE" | Out-Null
    $initial = @{
        ok=$true; mode='preflight'; empty_discovery_required=$true; model_inferences=0
        complete_trial_boundary_qualified=$false; prompt_requests=0; observed_fixture_entrypoints=3
        initial_discovery_empty=$true; discovered_outside_watched_trees=0; cli_sha256=$cli
        controller_sha256=(Get-FileHash tools/qualify_skill_inventory.py).Hash.ToLowerInvariant()
        outside_by_scope=@{user=0;repo=0}; outside_enabled_before_controls=0
        private='private-host'
    }
    $status = 0
    switch ($env:CASE) {
        'early-outside' {
            $initial.ok=$false; $initial.initial_discovery_empty=$false
            $initial.discovered_outside_watched_trees=1; $initial.outside_by_scope.user=1; $status=3
        }
        'early-prompt' { $initial.prompt_requests=1 }
        'early-drift' { $initial.controller_sha256='private-host' }
        'early-mixed' { $initial.context_sha256='private-host' }
        'early-status' { $status=3 }
        'early-missing' { $initial.observed_fixture_entrypoints=2 }
        'early-error' { $status=1 }
    }
    $initial | ConvertTo-Json
    exit $status
}
if ($args[1] -eq 'tools/qualify_trial_context.py') {
    if (!(Test-Path "early-$env:CASE")) { throw 'Missing preflight' }
    New-Item -ItemType File -Path "captured-$env:CASE" | Out-Null
    $out = $args[[array]::IndexOf($args, '--output')+1]
    New-Item -ItemType Directory -Path $out | Out-Null
    'synthetic-context' | Set-Content (Join-Path $out 'qualification.json')
    $context = @{ok=$true; cli_sha256=$cli; model_inferences=0; complete_trial_boundary_qualified=$false; workspace='private-host'; checks=@{native_command=$true}}
    if ($env:CASE -like 'capture-*') {
        $context.ok=$false
        $context.checks.native_command=$false
        $code = if ($env:CASE -eq 'capture-text') { 'private-host' } else { -1073741502 }
        if ($env:CASE -eq 'capture-overflow') { $code=4294967296L }
        if ($env:CASE -eq 'capture-boolean') { $code=$false }
        $dir = New-Item -ItemType Directory -Path (Join-Path $out 'native-command')
        $file = Join-Path $dir.FullName 'observations.json'
        $command = @{id=2;result=@{exitCode=$code;stderr='private-host'}}
        if ($env:CASE -like 'capture-rpc*') {
            $command = @{id=2;error=@{code=-32603;message='private-host';data='private-host'}}
            if ($env:CASE -eq 'capture-rpc-denied') { $command.error.message='private-host (os error 5)' }
            switch ($env:CASE) {
                'capture-rpc-environment' { $command.error.message='local environment is not configured' }
                'capture-rpc-proxy' { $command.error.message='failed to start managed network proxy: private-host' }
                'capture-rpc-create' { $command.error.message='failed to spawn command: private-host' }
                'capture-rpc-prepare' { $command.error.message='exec failed: private-host' }
                'capture-rpc-mxc' { $command.error.message='exec failed: native MXC is unavailable on this Windows build' }
                'capture-rpc-executor' { $command.error.message='exec failed: unsupported operation: native MXC is unavailable on this executor' }
                'capture-rpc-managed' { $command.error.message='exec failed: unsupported operation: managed networking requires an executor-local proxy' }
                'capture-rpc-unsupported' { $command.error.message='exec failed: unsupported operation: private-host' }
                'capture-rpc-multiple' { $command.error.message='failed to spawn command: private-host (os error 3)' }
                'capture-rpc-fake-prefix' { $command.error.message='private-host exec failed: private-host' }
                'capture-rpc-wrong-id' { $command.id=1 }
                'capture-rpc-text-id' { $command.id='2' }
            }
            if ($env:CASE -eq 'capture-rpc-both') { $command.result=@{exitCode=0} }
            if ($env:CASE -eq 'capture-rpc-malformed') { $command.error.message=@('private-host') }
            if ($env:CASE -eq 'capture-rpc-unknown') { $command.error.code=4294967295L }
        }
        @{command=$command} | ConvertTo-Json -Depth 5 | Set-Content $file
        if ($env:CASE -eq 'capture-malformed') { 'private-host' | Set-Content $file }
        $context.evidence_sha256=@{'native-command/observations.json'=(Get-FileHash $file).Hash.ToLowerInvariant()}
        if ($env:CASE -eq 'capture-drift') { Add-Content $file ' ' }
        if ($env:CASE -eq 'capture-invalid') { 'private-host'; exit 1 }
        if ($env:CASE -eq 'capture-combined') {
            $context.checks.host_shell_countercontrol=$false
            $context.checks.matched_disabled_profile_context=$false
            $context.checks.profile_skill_addition=$false
            $context.checks.matched_prefix=$false
            $context.checks.baseline_transport=$true
        }
        if ($env:CASE -eq 'capture-other') { $context.checks=@{native_command=$true;'private-host'=$false} }
        $context | ConvertTo-Json -Depth 4
        exit 1
    }
    if ($env:CASE -eq 'hidden-failure') { $context.checks.native_command=$false }
    if ($env:CASE -eq 'text-check') { $context.checks.native_command='true' }
    if ($env:CASE -eq 'text-ok') { $context.ok='false' }
    if ($env:CASE -eq 'text-count') { $context.model_inferences='0' }
    if ($env:CASE -eq 'null-boundary') { $context.complete_trial_boundary_qualified=$null }
    $context | ConvertTo-Json
    exit 0
}
if ($args[1] -ne 'tools/qualify_skill_inventory.py' -or $args -notcontains '--require-empty') {throw 'Unexpected call'}
New-Item -ItemType File -Path "discovered-$env:CASE" | Out-Null
$out=$args[[array]::IndexOf($args, '--qualification')+1]
$report=@{
    ok=$true; mode='requests'; empty_discovery_required=$true; model_inferences=0
    initial_names=3; updated_names=4; protected_fixture_entrypoints=3
    outside_enabled_with_controls=0; transient_changes_rejected=4; distinct_sessions=19
    drift_rejected_before_launch=@('relocated','added')
    matched_requests=@('startup','empty','baseline','intervention','replacement','refrozen','restored')
    global_changes_rejected=@('AGENTS.md','AGENTS.override.md')
    project_changes_rejected=@('AGENTS.md','AGENTS.override.md')
    suppressed_project_changes_rejected=@('AGENTS.md','AGENTS.override.md')
    complete_trial_boundary_qualified=$false; observed_fixture_entrypoints=3
    initial_discovery_empty=$true; discovered_outside_watched_trees=0; cli_sha256=$cli
    context_sha256=(Get-FileHash (Join-Path $out 'qualification.json')).Hash.ToLowerInvariant()
    controller_sha256=(Get-FileHash tools/qualify_skill_inventory.py).Hash.ToLowerInvariant()
    outside_by_scope=@{user=0;repo=0}; outside_enabled_before_controls=0
    private='private-host'
}
$status=0
switch ($env:CASE) {
    { $_ -in 'outside','disabled','overcount','sent','false-prompts','hidden-session' } {
        $status=3
        $report.mode='discovery'
        $report.prompt_requests=0
        foreach ($key in @(
            'distinct_sessions','matched_requests','protected_fixture_entrypoints','initial_names','updated_names',
            'outside_enabled_with_controls','transient_changes_rejected','drift_rejected_before_launch',
            'global_changes_rejected','project_changes_rejected','suppressed_project_changes_rejected'
        )) { $report.Remove($key) }
        $report.ok=$false
        $report.initial_discovery_empty=$false
        $report.discovered_outside_watched_trees=2
        $report.outside_by_scope=@{user=1;repo=1}
        $report.outside_enabled_before_controls=switch ($_) {
            'outside' { 1 }
            'disabled' { 0 }
            'overcount' { 3 }
            default { 0 }
        }
    }
    'hidden-user' { $report.outside_by_scope.user=1 }
    'hidden-enabled' { $report.outside_enabled_before_controls=1 }
    'missing-scope' { $report.outside_by_scope.Remove('repo') }
    'unexpected-scope' { $report.outside_by_scope.plugin=0 }
    'wrong-shape' { $report.outside_by_scope=@(0,0) }
    'text-enabled' { $report.outside_enabled_before_controls='0' }
    'negative-enabled' { $report.outside_enabled_before_controls=-1 }
    'offset' { $report.outside_by_scope=@{user=-1;repo=1} }
    'false-repo' { $report.outside_by_scope.repo=$false }
    'mismatch' {$report.cli_sha256='wrong'}
    'drift' {$report.controller_sha256='wrong'}
    'stale' {$report.context_sha256='wrong'}
    'zero' {$report.observed_fixture_entrypoints=0}
    'inference' {$report.model_inferences=1}
    'invalid' {$report.initial_discovery_empty='false'}
    'contradiction' {$report.discovered_outside_watched_trees=1}
    'false-prompts' {$report.prompt_requests=$false}
    'sent' {$report.prompt_requests=1}
    'hidden-session' {$report.distinct_sessions=1}
    'discovery-only' {$report.mode='discovery'; $report.prompt_requests=0}
    'diagnostic' {$report.empty_discovery_required=$false}
    'text-sessions' {$report.distinct_sessions='19'}
    'short-sessions' {$report.distinct_sessions--}
    'missing-restoration' {$report.matched_requests=$report.matched_requests[0..5]}
    'outside-active' {$report.outside_enabled_with_controls=1}
    'duplicate' {$report.matched_requests[2]='empty'}
    'scalar' {$report.drift_rejected_before_launch='relocated'}
    'missing-rejection' {$report.Remove('suppressed_project_changes_rejected')}
    'nested' {$report.project_changes_rejected[1]=@('AGENTS.override.md')}
    'text-guides' {$report.observed_fixture_entrypoints='3'}
    'fraction' {$report.model_inferences=0.25}
    'array' {$report=@($report)}
    'negative' {$report.discovered_outside_watched_trees=-1}
    'false-hash' {$report.controller_sha256=$true}
    'swapped-exit' {$status=3}
    'exit' {$status=1}
}
$wire = ConvertTo-Json -InputObject $report -Compress
switch ($env:CASE) {
    'duplicate-count' { $wire.Insert(1, '"model_inferences":1,') }
    'escaped-count' { $wire.Insert(1, '"model_\u0069nferences":1,') }
    'case-count' { $wire.Insert(1, '"MODEL_INFERENCES":1,') }
    'duplicate-scope' { $wire.Replace('"outside_by_scope":{', '"outside_by_scope":{"user":42,') }
    'duplicate-in-array' { $wire.Insert(1, '"details":[{"ok":false,"ok":true}],') }
    'wire-comment' { $wire.Insert(1, '/*private-host*/') }
    'trailing-comma' { $wire.Insert($wire.Length-1, ',') }
    default { $wire }
}
exit $status
