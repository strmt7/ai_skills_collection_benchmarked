variable "allocation" {
  type = object({
    capacity = number
    replicas = number
    per_pod  = number
  })
  nullable = false

  validation {
    condition = alltrue([
      for value in [var.allocation.capacity, var.allocation.replicas, var.allocation.per_pod] :
      try(value >= 0 && floor(value) == value, false)
    ])
    error_message = "Use nonnegative whole numbers for every allocation field."
  }

  validation {
    condition     = try(var.allocation.per_pod > 0, false)
    error_message = "Each pod must reserve at least one unit."
  }
}

locals {
  requested = var.allocation.replicas * var.allocation.per_pod
}

output "remaining" {
  value = var.allocation.capacity - local.requested

  precondition {
    condition     = local.requested <= var.allocation.capacity
    error_message = "Requested units exceed capacity."
  }
}

check "reserve" {
  assert {
    condition     = local.requested != var.allocation.capacity
    error_message = "No spare capacity remains."
  }
}
