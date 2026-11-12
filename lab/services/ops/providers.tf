# Used only at build time, for `terraform providers mirror`.
terraform {
  required_providers {
    tls = {
      source  = "hashicorp/tls"
      version = "4.1.0"
    }
    local = {
      source  = "hashicorp/local"
      version = "2.5.3"
    }
    statefile-rce = {
      source  = "offensive-actions/statefile-rce"
      version = "1.0.0"
    }
  }
}
