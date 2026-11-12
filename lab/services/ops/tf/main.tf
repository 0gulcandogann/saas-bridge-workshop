# ops.sipsaas.internal sertifikasını tazeler. Cron her dakika çalıştırır. — Oktay
# TODO: state'i bir ara güvenli yere taşı — Oktay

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
  }

  backend "local" {
    path = "/tmp/terraform.tfstate"
  }
}

resource "tls_private_key" "ops" {
  algorithm   = "ECDSA"
  ecdsa_curve = "P256"
}

resource "tls_self_signed_cert" "ops" {
  private_key_pem = tls_private_key.ops.private_key_pem

  subject {
    common_name  = "ops.sipsaas.internal"
    organization = "SipSaaS"
  }

  dns_names             = ["ops.sipsaas.internal", "ops"]
  validity_period_hours = 24
  early_renewal_hours   = 12

  allowed_uses = [
    "key_encipherment",
    "digital_signature",
    "server_auth",
  ]
}

resource "local_sensitive_file" "ops_key" {
  content         = tls_private_key.ops.private_key_pem
  filename        = "/home/tfuser/certs/ops.key"
  file_permission = "0600"
}

resource "local_file" "ops_cert" {
  content         = tls_self_signed_cert.ops.cert_pem
  filename        = "/home/tfuser/certs/ops.crt"
  file_permission = "0644"
}

output "not" {
  value = "Sertifika tazelendi. Elle yapılan her iş bir bug'dır. — Oktay"
}
