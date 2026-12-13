# アラート通知先のメールアドレス変数（実値は terraform.tfvars 等から渡す）
variable "alert_email" {
  description = "Lambdaエラー通知を受信するメールアドレス"
  type        = string
}

# Lambdaエラー通知用のSNSトピック
resource "aws_sns_topic" "lambda_error_topic" {
  name = "aws-weather-etl-lambda-errors"
}

# SNSトピックへメール通知先を登録するサブスクリプション
resource "aws_sns_topic_subscription" "email_target" {
  topic_arn = aws_sns_topic.lambda_error_topic.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
