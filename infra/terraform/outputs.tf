output "buckets" {
  value = { for k, b in aws_s3_bucket.dados : k => b.bucket }
}

output "athena_workgroup" {
  value = aws_athena_workgroup.escolas.name
}

output "glue_database" {
  value = aws_glue_catalog_database.curated.name
}
