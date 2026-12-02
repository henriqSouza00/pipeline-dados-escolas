# Versão AWS mínima e barata: S3 (landing + warehouse), Glue Catalog, Athena com limite de custo
# por consulta, regras DQDL e um orçamento com alerta por e-mail.
# NÃO cria Glue Jobs, EMR nem Redshift (cobram por hora). Sempre rodar `terraform destroy` no fim.

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 5.0" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "aws" {
  region = var.regiao
  default_tags { tags = { projeto = var.projeto } }
}

resource "random_id" "sufixo" { byte_length = 3 }

locals {
  prefixo = "${var.projeto}-${random_id.sufixo.hex}"
}

# ---------------------------------------------------------------- S3
resource "aws_s3_bucket" "dados" {
  for_each      = toset(["landing", "warehouse", "athena-resultados"])
  bucket        = "${local.prefixo}-${each.key}"
  force_destroy = true            # projeto de estudo: destroy apaga mesmo com arquivos
}

resource "aws_s3_bucket_public_access_block" "dados" {
  for_each                = aws_s3_bucket.dados
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "landing" {
  bucket = aws_s3_bucket.dados["landing"].id
  rule {
    id     = "expira-bruto"
    status = "Enabled"
    filter {}
    expiration { days = 30 }      # bruto já virou Iceberg; não precisa guardar para sempre
  }
}

# ---------------------------------------------------------------- Glue Catalog + Athena
resource "aws_glue_catalog_database" "curated" {
  name = "escolas_curated"
}

resource "aws_athena_workgroup" "escolas" {
  name          = "escolas"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration = true
    bytes_scanned_cutoff_per_query  = 1073741824   # 1 GB: consulta maior que isso é cancelada
    result_configuration {
      output_location = "s3://${aws_s3_bucket.dados["athena-resultados"].bucket}/"
    }
  }
}

# ---------------------------------------------------------------- Qualidade (DQDL)
resource "aws_glue_data_quality_ruleset" "alunos" {
  name    = "escolas-alunos"
  ruleset = file("${path.module}/regras/alunos.dqdl")
}

resource "aws_glue_data_quality_ruleset" "parcelas" {
  name    = "escolas-parcelas"
  ruleset = file("${path.module}/regras/parcelas.dqdl")
}

# ---------------------------------------------------------------- Orçamento
resource "aws_budgets_budget" "mensal" {
  name         = "${var.projeto}-orcamento"
  budget_type  = "COST"
  limit_amount = var.orcamento_usd
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 50
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.email_alerta]
  }
}
