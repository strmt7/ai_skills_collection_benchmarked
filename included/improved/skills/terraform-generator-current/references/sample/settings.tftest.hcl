variables {
  project_name = "demo"
  tags         = { owner = "shared", tier = "standard" }
  services = {
    api    = { replicas = 0, tags = { tier = "fast" } }
    batch  = { enabled = false }
    worker = {}
  }
}

run "explicit_and_default_values" {
  command = plan

  assert {
    condition     = output.settings["api"].replicas == 0 && output.settings["api"].enabled
    error_message = "An explicit zero must survive defaulting."
  }

  assert {
    condition     = !output.settings["batch"].enabled && output.settings["batch"].replicas == 0
    error_message = "Disabling must keep the service key with zero replicas."
  }

  assert {
    condition     = output.settings["worker"].replicas == 1 && output.settings["worker"].enabled
    error_message = "Omitted properties must use the declared defaults."
  }

  assert {
    condition     = output.settings["api"].tags.owner == "shared" && output.settings["api"].tags.tier == "fast"
    error_message = "Local tags must override only matching shared keys."
  }
}

run "blank_project" {
  command = plan
  variables {
    project_name = " "
  }
  expect_failures = [var.project_name]
}

run "fractional_replicas" {
  command = plan
  variables {
    services = { worker = { replicas = 1.5 } }
  }
  expect_failures = [var.services]
}

run "null_service" {
  command = plan
  variables {
    services = { worker = null }
  }
  expect_failures = [var.services]
}
