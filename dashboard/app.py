from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd
import streamlit as st

from charts import render_dual_axis_chart, render_japan_map
from components import render_noc_card
from config import CITIES, NOC_CSS, format_weather_with_emoji
from data_loader import fetch_daily_precipitation, fetch_realtime_weather, load_weather_data

# 画面全体の基本設定（横幅いっぱい・サイドバーを開いた状態で開始）
st.set_page_config(
    page_title="都市別の現在天気と過去推移",
    page_icon="🌤️",
    layout="wide",
    initial_sidebar_state="expanded",
)
# ダーク基調のスタイルシートを差し込む
st.markdown(NOC_CSS, unsafe_allow_html=True)


# サイドバーの更新ボタン（60秒以内の連打を制限）と稼働ステータスを描画する
def _draw_sidebar_controls(records: pd.DataFrame, selectable_cities: list[str]) -> None:
    with st.sidebar:
        st.markdown("### 監視メニュー")
        if st.button("最新情報を再取得", use_container_width=True):
            now_epoch = datetime.now().timestamp()
            prev_epoch = st.session_state.get("last_manual_refresh", 0.0)
            if now_epoch - prev_epoch >= 60:
                st.session_state["last_manual_refresh"] = now_epoch
                st.cache_data.clear()
                st.rerun()
            remain = int(60 - (now_epoch - prev_epoch))
            st.warning(f"再取得まであと {remain} 秒待ってください。")

        newest_raw = records["fetched_at"].dropna().max()
        st.markdown("---")
        if pd.notna(newest_raw):
            parsed = pd.to_datetime(newest_raw)
            jst_zone = ZoneInfo("Asia/Tokyo")
            newest_jst = parsed.tz_localize("UTC").tz_convert(jst_zone) if parsed.tzinfo is None else parsed.tz_convert(jst_zone)
            elapsed_hours = (datetime.now(jst_zone) - newest_jst).total_seconds() / 3600
            stamp = newest_jst.strftime("%Y-%m-%d %H:%M JST")
            if elapsed_hours <= 26:
                st.success(f"日次バッチ正常\n\n最終実行: `{stamp}`\n\n対象: {len(selectable_cities)} 都市")
            else:
                st.warning(f"更新が遅れている可能性\n\n最終実行: `{stamp}`")


# 画面の入り口関数（読込 -> 都市選択 -> 地図とカード -> グラフと表の順に描画）
def main() -> None:
    st.title("都市別の現在天気と過去推移")

    try:
        with st.spinner("蓄積データを読み込み中..."):
            all_rows = load_weather_data()
    except Exception as exc:
        st.error(f"データ取得に失敗しました: {exc}")
        return

    if all_rows.empty:
        st.warning("表示できる履歴がまだありません。")
        return

    # 蓄積済みの都市だけをマスタ順で候補に並べる（仙台は初回バッチ実行後に自動追加）
    stored_names = set(all_rows["city_kanji"].unique().tolist())
    selectable = [entry["kanji"] for entry in CITIES if entry["kanji"] in stored_names] or sorted(stored_names)

    # 地図クリック直後の再描画で、セレクトボックス生成前に選択値を差し替える
    if "pending_city" in st.session_state:
        st.session_state["selected_city"] = st.session_state.pop("pending_city")
    if st.session_state.get("selected_city") not in selectable:
        st.session_state["selected_city"] = "東京" if "東京" in selectable else selectable[0]

    target_city = st.sidebar.selectbox("表示する都市", selectable, key="selected_city")
    _draw_sidebar_controls(all_rows, selectable)

    # 選択都市の履歴に日次降水量を日付で結合し、現在値も別ルートで取得する
    target_df = all_rows[all_rows["city_kanji"] == target_city].sort_values("date").reset_index(drop=True)
    rain_df = fetch_daily_precipitation(target_city)
    target_df = pd.merge(target_df, rain_df, on="date", how="left") if not rain_df.empty else target_df.assign(precipitation_sum=0.0)
    current_obs, fetch_err = fetch_realtime_weather(target_city)
    fallback_clock = datetime.now(ZoneInfo("Asia/Tokyo")).strftime("%Y-%m-%d %H:%M")

    # 上段：日本地図パネルとリアルタイム2x2カード
    map_pane, live_pane = st.columns([1.05, 1.95], gap="large")
    with map_pane:
        st.markdown('<div class="noc-section-header">拠点マップ（クリックで切替）</div>', unsafe_allow_html=True)
        picked = st.plotly_chart(
            render_japan_map(target_city),
            use_container_width=True,
            key=f"japan_map_{target_city}",
            on_select="rerun",
            selection_mode="points",
            config={"displayModeBar": False},
        )
        if picked and picked.selection and picked.selection.points:
            chosen = picked.selection.points[0].get("customdata")
            if chosen in selectable and chosen != target_city:
                st.session_state["pending_city"] = chosen
                st.rerun()

    with live_pane:
        if current_obs:
            clock_label = current_obs["time"].split("T")[-1] if "T" in current_obs["time"] else fallback_clock
            st.markdown(
                f'<div class="noc-section-header"><span class="status-dot"></span> 現在の気象（{target_city} / {clock_label}）</div>',
                unsafe_allow_html=True,
            )
            sky_label = format_weather_with_emoji(current_obs["weather_desc"])
            rain_mm = float(current_obs.get("precipitation") or 0.0)
            hum_raw = current_obs.get("humidity")
            hum_label = f"{int(hum_raw)} %" if pd.notna(hum_raw) else "-"
            wet_alert = rain_mm > 0 or any(mark in sky_label for mark in ["雨", "雷", "☔", "🌧️", "⛈️", "🌦️"])

            top_left, top_right = st.columns(2, gap="medium")
            with top_left:
                render_noc_card("天気", sky_label, sub_text="即時取得", value_class="noc-weather-value", alert=wet_alert)
            with top_right:
                render_noc_card("気温", f'{current_obs["temp"]:.1f} ℃', sub_text=f'風速 {current_obs["wind_speed"]:.1f} km/h')

            bot_left, bot_right = st.columns(2, gap="medium")
            with bot_left:
                render_noc_card("湿度", hum_label, sub_text="相対湿度")
            with bot_right:
                render_noc_card(
                    "降水量",
                    f"{rain_mm:.1f} mm",
                    sub_text="降水あり" if rain_mm > 0 else "降水なし",
                    value_color="#ff4d6d" if rain_mm > 0 else "#00f0ff",
                    alert=rain_mm > 0,
                )
        else:
            st.warning(f"現在値を取得できませんでした: {fetch_err}")

    # 中段：直近の日次バッチ結果カード
    newest_day = target_df.iloc[-1]
    day_title = newest_day["date"].strftime("%Y-%m-%d")
    st.markdown(f'<div class="noc-section-header">最新の日次データ（{target_city} / {day_title}）</div>', unsafe_allow_html=True)

    daily_sky = format_weather_with_emoji(newest_day["weather_desc"], newest_day.get("weather_code"))
    rise_hm = str(newest_day["sunrise"])[-5:] if pd.notna(newest_day["sunrise"]) else "-"
    set_hm = str(newest_day["sunset"])[-5:] if pd.notna(newest_day["sunset"]) else "-"

    c1, c2, c3, c4 = st.columns([1.3, 1.0, 1.0, 1.1], gap="medium")
    with c1:
        render_noc_card("日次天気", daily_sky, value_class="noc-weather-value", min_height=105)
    with c2:
        render_noc_card("最高気温", f'{newest_day["temp_max"]:.1f} ℃', value_color="#ff5e7e", min_height=105)
    with c3:
        render_noc_card("最低気温", f'{newest_day["temp_min"]:.1f} ℃', value_color="#fbbf24", min_height=105)
    with c4:
        render_noc_card("日の出 / 日の入り", f"{rise_hm} / {set_hm}", min_height=105)

    # 下段：2軸複合グラフと履歴一覧表（weather_codeから天気表記を引き直して過去の「その他」を解消）
    st.plotly_chart(render_dual_axis_chart(target_df, target_city), use_container_width=True, config={"displayModeBar": False})
    st.markdown('<div class="noc-section-header">蓄積データ一覧</div>', unsafe_allow_html=True)

    view_df = target_df.sort_values("date", ascending=False).copy()
    view_df["date"] = view_df["date"].dt.strftime("%Y-%m-%d")
    view_df["weather_desc"] = view_df.apply(
        lambda row: format_weather_with_emoji(row["weather_desc"], row.get("weather_code")),
        axis=1,
    )
    rename_map = {
        "date": "日付",
        "city_kanji": "都市",
        "weather_desc": "天気",
        "temp_max": "最高気温 (℃)",
        "temp_min": "最低気温 (℃)",
        "precipitation_sum": "降水量 (mm)",
        "sunrise": "日の出",
        "sunset": "日の入り",
        "fetched_at": "取得時刻",
    }
    st.dataframe(view_df[list(rename_map.keys())].rename(columns=rename_map), use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
