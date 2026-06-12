import warnings
warnings.filterwarnings("ignore")

import pandas as pd
import yfinance as yf
import streamlit as st
from ta.trend import PSARIndicator, MACD


st.set_page_config(
    page_title="日本株 陽転スクリーナー",
    layout="wide"
)

st.title("日本株 パラボリック陽転スクリーナー")

st.write("パラボリックSAR陽転 + MACD上向き + 60日移動平均線上 を満たす銘柄を抽出します。")
st.sidebar.header("抽出条件")

use_psar = st.sidebar.checkbox("パラボリック陽転", value=True)
use_macd = st.sidebar.checkbox("MACD > シグナル", value=True)
use_ma60 = st.sidebar.checkbox("終値 > 60日移動平均", value=True)
use_volume = st.sidebar.checkbox("出来高 > 20日平均出来高", value=False)

@st.cache_data
def load_stocks():
    stocks = []
    with open("stocks.csv", "r", encoding="utf-8-sig") as f:
        for line in f:
            ticker, name = line.strip().split(",", 1)
            stocks.append({
                "ticker": ticker,
                "name": name
            })
    return stocks


def screen_stocks(stocks, use_psar, use_macd, use_ma60, use_volume):
    results = []
    progress_bar = st.progress(0)
    status_text = st.empty()

    for i, stock in enumerate(stocks, start=1):
        ticker = stock["ticker"]
        name = stock["name"]

        status_text.write(f"[{i}/{len(stocks)}] {ticker} {name} を確認中...")

        try:
            data = yf.download(
                ticker,
                period="6mo",
                interval="1d",
                progress=False,
                auto_adjust=False,
                threads=False
            )

            if data.empty:
                continue

            data.columns = data.columns.get_level_values(0)

            psar = PSARIndicator(
                high=data["High"],
                low=data["Low"],
                close=data["Close"]
            )

            data["PSAR"] = psar.psar()

            macd = MACD(close=data["Close"])
            data["MACD"] = macd.macd()
            data["MACD_signal"] = macd.macd_signal()
            data["MA60"] = data["Close"].rolling(60).mean()
            data["Volume_MA20"] = data["Volume"].rolling(20).mean()

            data = data.dropna()

            if len(data) < 3:
                continue

            yesterday = data.iloc[-2]
            today = data.iloc[-1]

            condition = True

            if use_psar:
                condition = condition and yesterday["Close"] < yesterday["PSAR"] and today["Close"] > today["PSAR"]

            if use_macd:
                macd_cross_today = (
                    yesterday["MACD"] <= yesterday["MACD_signal"]
                    and today["MACD"] > today["MACD_signal"]
                )

                two_days_ago = data.iloc[-3]

                macd_cross_yesterday = (
                    two_days_ago["MACD"] <= two_days_ago["MACD_signal"]
                    and yesterday["MACD"] > yesterday["MACD_signal"]
                )

                condition = condition and (macd_cross_today or macd_cross_yesterday)

            if use_ma60:
                condition = condition and today["Close"] > today["MA60"]

            if use_volume:
                condition = condition and today["Volume"] > today["Volume_MA20"]

            if condition:
                results.append({
                    "銘柄コード": ticker,
                    "銘柄名": name,
                    "判定日": data.index[-1],
                    "株価": round(today["Close"], 2),
                    "パラボリックSAR": round(today["PSAR"], 2),
                    "MACD": round(today["MACD"], 2),
                    "シグナル": round(today["MACD_signal"], 2),
                    "60日平均": round(today["MA60"], 2),
                    "60日平均": round(today["MA60"], 2)
                })

        except Exception:
            pass

        progress_bar.progress(i / len(stocks))

    status_text.write("スクリーニング完了")
    return pd.DataFrame(results)


stocks = load_stocks()

mode = st.radio(
    "対象銘柄数",
    ["20銘柄でテスト", "全銘柄"],
    horizontal=True
)

if mode == "20銘柄でテスト":
    target_stocks = stocks[:20]
else:
    target_stocks = stocks

st.write(f"対象銘柄数：{len(target_stocks)}")

if st.button("スクリーニング開始"):
    df = screen_stocks(target_stocks, use_psar, use_macd, use_ma60, use_volume)

    st.subheader("結果")
    st.write(f"陽転銘柄数：{len(df)}")

    if len(df) > 0:
        st.dataframe(df, use_container_width=True)

        csv = df.to_csv(index=False, encoding="utf-8-sig")

        st.download_button(
            label="CSVをダウンロード",
            data=csv,
            file_name="陽転銘柄一覧.csv",
            mime="text/csv"
        )
    else:
        st.info("条件に一致する銘柄はありませんでした。")