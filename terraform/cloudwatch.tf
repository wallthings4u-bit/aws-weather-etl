# Lambda関数のErrorsメトリクスを監視し、1件以上のエラーでSNSへ通知するアラーム
resource "aws_cloudwatch_metric_alarm" "lambda_error_alarm" {
  alarm_name          = "aws-weather-etl-lambda-error-alarm"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "Errors"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Sum"
  threshold           = 1
  alarm_description   = "Weather ETL Lambda関数（weather_ingestor）でエラーが発生しました。"
  # 実行がない時間帯（データ欠損）は正常扱いにして誤検知を防ぐ
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = aws_lambda_function.weather_ingestor.function_name
  }

  alarm_actions = [aws_sns_topic.lambda_error_topic.arn]
}
