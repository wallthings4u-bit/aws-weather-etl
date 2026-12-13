import json
import logging
from datetime import datetime
import pandas as pd
import requests

from config import CITIES, JST
from storage import build_weather_dataframe, save_parquet_to_s3

# CloudWatch LogsへINFOレベル以上の実行ログを出す設定
logger = logging.getLogger()
logger.setLevel(logging.INFO)


# 全都市の緯度・経度をカンマ区切りにしてOpen-Meteo APIを1回で呼ぶ
def fetch_weather_data() -> list[dict]:
    lats = ",".join(str(c["lat"]) for c in CITIES)
    lons = ",".join(str(c["lon"]) for c in CITIES)

    api_host = ".".join(["api", "open-meteo", "com"])
    url = f"https://{api_host}/v1/forecast"
    params = {
        "latitude": lats,
        "longitude": lons,
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,sunrise,sunset",
        "hourly": "relative_humidity_2m",
        "timezone": "Asia/Tokyo",
        "forecast_days": 1,
    }

    # 15秒でタイムアウトさせ、HTTPエラー時は例外を投げて異常通知へつなぐ
    response = requests.get(url, params=params, timeout=15)
    response.raise_for_status()
    return response.json()


# S3保存前に件数・都市一致・欠損・値の範囲を検証する品質ゲート
def validate_weather_data(df: pd.DataFrame) -> None:
    # 1. レコード件数チェック（CITIESマスタの件数と動的に一致するか）
    if len(df) != len(CITIES):
        raise ValueError(
            f"Data Quality Error: 取得件数({len(df)})が対象都市数({len(CITIES)})と不一致です"
        )

    # 2. 都市名の重複・欠落チェック
    expected_cities = {c["name"] for c in CITIES}
    actual_cities = set(df["city"].tolist())
    if actual_cities != expected_cities:
        raise ValueError(
            f"Data Quality Error: 都市リストが不一致です (差分: {expected_cities ^ actual_cities})"
        )

    # 3. 全カラム共通の欠損（NULL / NaN）チェック（新規追加項目も自動で検証対象）
    if df.isnull().any().any():
        null_cols = df.columns[df.isnull().any()].tolist()
        raise ValueError(f"Data Quality Error: 欠損値(NULL)が検出されました: {null_cols}")

    # 4. 気象データのドメイン値・整合性チェック（対象カラムが存在する場合のみ検証）
    if "temp_max" in df.columns and "temp_min" in df.columns:
        if not df["temp_max"].between(-50.0, 50.0).all() or not df["temp_min"].between(-50.0, 50.0).all():
            raise ValueError("Data Quality Error: 気温が許容範囲(-50℃〜50℃)外です")
        if (df["temp_max"] < df["temp_min"]).any():
            raise ValueError("Data Quality Error: 最高気温が最低気温を下回っています")

    if "precipitation_sum" in df.columns:
        if (df["precipitation_sum"] < 0.0).any():
            raise ValueError("Data Quality Error: 降水量が負の値になっています")

    if "humidity_mean" in df.columns:
        if not df["humidity_mean"].between(0.0, 100.0).all():
            raise ValueError("Data Quality Error: 平均湿度が許容範囲(0%〜100%)外です")

    logger.info("Data quality validation passed successfully (%d records).", len(df))


# DockerfileのCMDから毎日23:00 JSTに最初に呼ばれるメイン関数
def lambda_handler(event, context):
    now_jst = datetime.now(JST)
    logger.info("Starting weather data ingestion at %s", now_jst.isoformat())

    # 1. 外部APIからデータ取得
    raw_data = fetch_weather_data()

    # 2. 表データへ整形し、S3保存前のデータ品質チェックを実行
    target_date, df = build_weather_dataframe(raw_data, now_jst)
    validate_weather_data(df)

    # 3. Parquet変換してS3へアップロード
    s3_key = save_parquet_to_s3(target_date, df)

    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Success", "s3_key": s3_key}),
    }
