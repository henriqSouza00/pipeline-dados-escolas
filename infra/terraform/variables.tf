variable "projeto" {
  type    = string
  default = "escolas-pipeline"
}

variable "regiao" {
  type    = string
  default = "us-east-1"
}

variable "orcamento_usd" {
  description = "Teto mensal; o alerta dispara em 50% dele."
  type        = string
  default     = "5"
}

variable "email_alerta" {
  description = "E-mail que recebe o alerta de orçamento (definir em terraform.tfvars, fora do git)."
  type        = string
}
