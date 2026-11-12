# Yalnızca build aşamasında `terraform providers mirror` için kullanılır.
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
