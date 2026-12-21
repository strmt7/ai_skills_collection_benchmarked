terraform {
  required_version = ">= 1.10, < 2.0"
}

variable "project_name" {
  type        = string
  nullable    = false
  description = "Nonblank project label for every service."

  validation {
    condition     = trimspace(var.project_name) != ""
    error_message = "Supply a nonblank project name."
  }
}

variable "tags" {
  type        = map(string)
  default     = {}
  nullable    = false
  description = "Shared tags. A service tag with the same key takes precedence."
}

variable "services" {
  description = "Stable service keys. Disabling a service preserves its resource identity."
  type = map(object({
    replicas = optional(number, 1)
    enabled  = optional(bool, true)
    tags     = optional(map(string), {})
  }))
  nullable = false

  validation {
    condition = alltrue([
      for key, service in var.services : service == null ? false : (
        trimspace(key) != "" && key == trimspace(key) &&
        service.replicas >= 0 && floor(service.replicas) == service.replicas
      )
    ])
    error_message = "Use nonblank keys without surrounding whitespace and non-null services with nonnegative integral replica counts."
  }
}

resource "terraform_data" "service" {
  for_each = var.services
  input = {
    project  = var.project_name
    enabled  = each.value.enabled
    replicas = each.value.enabled ? each.value.replicas : 0
    tags     = merge(var.tags, each.value.tags)
  }
}

output "settings" {
  description = "Effective settings indexed by stable service key."
  value       = { for key, service in terraform_data.service : key => service.input }
}
