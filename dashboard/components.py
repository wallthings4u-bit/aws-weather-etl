#リアルタイム 2×2 カードや日次カードなどの HTML 文字列生成
import streamlit as st

# NOC風カードの共通HTMLを組み立てて描画する補助関数
def render_noc_card(
    label: str,
    value: str,
    sub_text: str = "",
    value_class: str = "noc-metric-value",
    value_color: str = "",
    alert: bool = False,
    min_height: int = 118,
) -> None:
    card_cls = "noc-card noc-card-alert" if alert else "noc-card"
    color_style = f"color:{value_color};" if value_color else ""
    sub_html = f'<div class="noc-sub-value">{sub_text}</div>' if sub_text else ""

    st.markdown(
        f'<div class="{card_cls}" style="min-height:{min_height}px;">'
        f'<div class="noc-label">{label}</div>'
        f'<div class="{value_class}" style="{color_style}">{value}</div>'
        f'{sub_html}</div>',
        unsafe_allow_html=True,
    )
