# Amazon Athena ワークグループ（クエリ結果のS3出力先・暗号化・スキャン上限を強制）
resource "aws_athena_workgroup" "weather_wg" {
  name          = "${var.project_name}-workgroup"
  force_destroy = true

  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = false
    # 1クエリあたり10MB上限（連打や異常スキャンによる課金を防止）
    bytes_scanned_cutoff_per_query     = 10485760

    result_configuration {
      output_location = "s3://${aws_s3_bucket.data_lake.id}/athena-results/"

      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}
