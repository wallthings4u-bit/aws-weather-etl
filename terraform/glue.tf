# AWS Glue Data Catalog データベース（AthenaのSQLで扱いやすいようハイフンをアンダースコアへ変換）
resource "aws_glue_catalog_database" "weather_db" {
  name = "${replace(var.project_name, "-", "_")}_db"
}

# AWS Glue Data Catalog テーブル（Snappy圧縮Parquet + Partition Projection）
resource "aws_glue_catalog_table" "weather_daily" {
  name          = "weather_daily"
  database_name = aws_glue_catalog_database.weather_db.name
  table_type    = "EXTERNAL_TABLE"

  parameters = {
    "classification"            = "parquet"
    "parquet.compression"       = "SNAPPY"
    "EXTERNAL"                  = "TRUE"
    # Partition Projection 設定（Glue Crawler不要で新規日付パーティションを自動認識）
    "projection.enabled"        = "true"
    "projection.year.type"      = "integer"
    "projection.year.range"     = "2025,2035"
    "projection.year.digits"    = "4"
    "projection.month.type"     = "integer"
    "projection.month.range"    = "1,12"
    "projection.month.digits"   = "2"
    "projection.day.type"       = "integer"
    "projection.day.range"      = "1,31"
    "projection.day.digits"     = "2"
    # Terraformの変数展開と区別するためパーティション変数は $${...} でエスケープする
    "storage.location.template" = "s3://${aws_s3_bucket.data_lake.id}/raw/weather_daily/year=$${year}/month=$${month}/day=$${day}"
  }

  # S3キーのHiveパーティション列（year / month / day）
  partition_keys {
    name = "year"
    type = "string"
  }
  partition_keys {
    name = "month"
    type = "string"
  }
  partition_keys {
    name = "day"
    type = "string"
  }

  # Parquetファイルの配置パス・入出力フォーマット・スキーマ定義
  storage_descriptor {
    location      = "s3://${aws_s3_bucket.data_lake.id}/raw/weather_daily/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"

    ser_de_info {
      name                  = "ParquetHiveSerDe"
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
      parameters = {
        "serialization.format" = "1"
      }
    }

    # src/storage.py が出力するParquetカラム定義（項目追加時はここにも追記する）
    columns {
      name = "date"
      type = "string"
    }
    columns {
      name = "city"
      type = "string"
    }
    columns {
      name = "weather_code"
      type = "bigint"
    }
    columns {
      name = "weather_desc"
      type = "string"
    }
    columns {
      name = "temp_max"
      type = "double"
    }
    columns {
      name = "temp_min"
      type = "double"
    }
    columns {
      name = "precipitation_sum"
      type = "double"
    }
    columns {
      name = "humidity_mean"
      type = "double"
    }
    columns {
      name = "sunrise"
      type = "string"
    }
    columns {
      name = "sunset"
      type = "string"
    }
    columns {
      name = "fetched_at"
      type = "string"
    }
  }
}
