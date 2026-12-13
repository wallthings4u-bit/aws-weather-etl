#Parquet 変換 ＋ S3 保存
import io
import logging
import os
from datetime import datetime
import boto3
import pandas as pd

from config import CITIES, WMO_WEATHER_MAP

logger = logging.getLogger(__name__)

# コンテナ起動時に1回だけS3クライアントと保存先バケット名を初期化する
s3_client = boto3.client("s3")
BUCKET_NAME = os.environ["S3_BUCKET_NAME"]


# APIレスポンスを都市ごとの表データへ整形する
def build_weather_dataframe(raw_data: list[dict], now_jst: datetime) -> tuple[str, pd.DataFrame]:
    records = []
    target_date = ""

    for city_info, city_weather in zip(CITIES, raw_data):
        daily = city_weather["daily"]
        hourly = city_weather.get("hourly", {})

        target_date = daily["time"][0]
        code = int(daily["weather_code"][0])

        # 降水量（mm）を取り出し、空やNoneなら0.0として扱う
        precip_list = daily.get("precipitation_sum", [0.0])
        precip_val = float(precip_list[0]) if precip_list and precip_list[0] is not None else 0.0

        # 24時間分の相対湿度から日平均湿度（%）を小数第1位まで算出する
        hum_list = [h for h in hourly.get("relative_humidity_2m", []) if h is not None]
        humidity_mean = round(sum(hum_list) / len(hum_list), 1) if hum_list else 0.0

        records.append({
            "date": target_date,
            "city": city_info["name"],
            "weather_code": code,
            "weather_desc": WMO_WEATHER_MAP.get(code, "その他"),
            "temp_max": float(daily["temperature_2m_max"][0]),
            "temp_min": float(daily["temperature_2m_min"][0]),
            "precipitation_sum": precip_val,
            "humidity_mean": humidity_mean,
            "sunrise": daily["sunrise"][0],
            "sunset": daily["sunset"][0],
            "fetched_at": now_jst.isoformat(),
        })

    return target_date, pd.DataFrame(records)


# 検証済みの表データをメモリ上でSnappy圧縮Parquetへ変換してS3へ保存する
def save_parquet_to_s3(target_date: str, df: pd.DataFrame) -> str:
    parquet_buffer = io.BytesIO()
    df.to_parquet(parquet_buffer, engine="pyarrow", compression="snappy", index=False)

    year, month, day = target_date.split("-")
    s3_key = f"raw/weather_daily/year={year}/month={month}/day={day}/weather_{year}{month}{day}.parquet"

    s3_client.put_object(
        Bucket=BUCKET_NAME,
        Key=s3_key,
        Body=parquet_buffer.getvalue(),
        ContentType="application/vnd.apache.parquet",
    )

    logger.info("Successfully uploaded Parquet data to s3://%s/%s", BUCKET_NAME, s3_key)
    return s3_key
