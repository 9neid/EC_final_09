import streamlit as st
import pandas as pd
from pathlib import Path
from datetime import date
import plotly.graph_objects as go

st.set_page_config(
    page_title="주식 비교와 물타기 계산기",
    layout="wide",
    initial_sidebar_state="expanded"
)

DATA_DIR = Path(__file__).resolve().parent / "data"

STOCK_FILES = {
    "삼성전자 (005930)": "삼성전자.csv",
    "현대차 (005380)": "현대차.csv",
    "네이버 (035420)": "네이버.csv",
    "KB금융 (105560)": "KB금융.csv",
    "셀트리온 (068270)": "셀트리온.csv",
    "포스코홀딩스 (005490)": "포스코홀딩스.csv",
    "한국전력 (015760)": "한국전력.csv",
    "KT&G (033780)": "KT&G.csv"
}

BENCHMARK_FILE = "kospi200.csv"
BENCHMARK_TICKER = "KOSPI 200"
BENCHMARK_COLOR = "#1b60b5"
PORTFOLIO_COLOR = "#D62728"


def load_stock_data():
    data_list = []

    for ticker, file_name in STOCK_FILES.items():
        file_path = DATA_DIR / file_name


        source = pd.read_csv(file_path, encoding="cp949")
        required_columns = ["일자", "종가"]
        missing_columns = []
        for column in required_columns:
            if column not in source.columns:
                missing_columns.append(column)

        if missing_columns:
            raise ValueError(f"{file_name}에 필요한 열이 없습니다: {missing_columns}")

        one = source[["일자", "종가"]].copy()
        one = one.rename(columns={"일자": "date", "종가": "close"})
        one["date"] = pd.to_datetime(one["date"], errors="coerce")
        one["close"] = pd.to_numeric(one["close"], errors="coerce")

        if one["date"].isna().any() or one["close"].isna().any():
            raise ValueError(f"{file_name}에 날짜 또는 종가가 비어 있거나 숫자가 아닌 행이 있습니다.")
        if one["date"].duplicated().any():
            raise ValueError(f"{file_name}에 같은 날짜가 중복되어 있습니다.")

        one["ticker"] = ticker
        data_list.append(one[["date", "ticker", "close"]])

    benchmark_path = DATA_DIR / BENCHMARK_FILE
    if not benchmark_path.exists():
        raise FileNotFoundError(f"필요한 기준지수 파일이 없습니다: {benchmark_path}")

    benchmark_source = pd.read_csv(benchmark_path, encoding="cp949")
    required_columns = ["일자", "종가"]
    missing_columns = []
    for column in required_columns:
        if column not in benchmark_source.columns:
            missing_columns.append(column)

    if missing_columns:
        raise ValueError(f"{BENCHMARK_FILE}에 필요한 열이 없습니다: {missing_columns}")

    benchmark = benchmark_source[["일자", "종가"]].copy()
    benchmark = benchmark.rename(columns={"일자": "date", "종가": "close"})
    benchmark["date"] = pd.to_datetime(benchmark["date"], errors="coerce")
    benchmark["close"] = pd.to_numeric(benchmark["close"], errors="coerce")

    if benchmark["date"].isna().any() or benchmark["close"].isna().any():
        raise ValueError(f"{BENCHMARK_FILE}에 날짜 또는 종가가 비어 있거나 숫자가 아닌 행이 있습니다.")
    if benchmark["date"].duplicated().any():
        raise ValueError(f"{BENCHMARK_FILE}에 같은 날짜가 중복되어 있습니다.")

    benchmark["ticker"] = BENCHMARK_TICKER
    data_list.append(benchmark[["date", "ticker", "close"]])

    return pd.concat(data_list, ignore_index=True)


def portfolio_dashboard():
    st.title("📈 가상 포트폴리오 대시보드")
    st.write("종목별 주가 흐름과 변동성을 비교하고, 선택한 비중으로 가상 포트폴리오를 구성합니다.")
    st.caption("가격 수익률 기준이며 배당금, 수수료, 세금은 반영하지 않습니다. \n 현재 가격은 2026년 12월 11일 종가입니다.")

    try:
        df = load_stock_data()
    except FileNotFoundError as error:
        st.error(f"기업별 CSV 파일을 찾지 못했습니다. data 폴더와 파일명을 확인하세요. {error}")
        st.stop()
    except (UnicodeDecodeError, pd.errors.ParserError, ValueError) as error:
        st.error(f"CSV 파일 형식을 확인하세요. {error}")
        st.stop()

    price_data = df.pivot(index="date", columns="ticker", values="close")
    price_data = price_data.sort_index()

    stock_list = sorted(
        ticker for ticker in price_data.columns if ticker != BENCHMARK_TICKER
    )
    st.sidebar.header("📈 포트폴리오 설정")
    selected_stocks = st.sidebar.multiselect(
        "분석할 종목을 선택하세요",
        stock_list,
        default=stock_list[:3]
    )

    if len(selected_stocks) < 1:
        st.warning("분석할 종목을 하나 이상 선택하세요.")
        st.stop()

    minimum_start_date = date(2025, 1, 2)
    comparison_prices = price_data[selected_stocks + [BENCHMARK_TICKER]].dropna()
    comparison_prices = comparison_prices.loc[
        comparison_prices.index >= pd.Timestamp(minimum_start_date)
    ]

    if len(comparison_prices) < 2:
        st.error("2025년 1월 2일 이후 선택 종목과 KOSPI 200의 공통 거래일이 부족합니다.")
        st.stop()

    start_date = st.sidebar.date_input(
        "분석 시작일",
        value=comparison_prices.index[0].date(),
        min_value=minimum_start_date,
        max_value=comparison_prices.index[-1].date(),
        help="선택한 날짜 이후 첫 공통 거래일부터 분석합니다."
    )
    comparison_prices = comparison_prices.loc[
        comparison_prices.index >= pd.Timestamp(start_date)
    ]

    if len(comparison_prices) < 2:
        st.error("선택한 시작일 이후 비교할 공통 거래일이 이틀 이상 필요합니다.")
        st.stop()

    benchmark_prices = comparison_prices[BENCHMARK_TICKER]
    selected_prices = comparison_prices[selected_stocks]

    st.subheader("가상 투자 설정")
    initial_amount = st.sidebar.number_input(
        "가상 투자금액 (원)",
        min_value=10000,
        value=10000000,
        step=10000
    )

    weight_mode = st.sidebar.radio("종목별 비중 설정", ["동일 비중", "직접 입력"])

    if weight_mode == "동일 비중":
        weight_list = [1 / len(selected_stocks) for ticker in selected_stocks]
    else:
        input_weights = []
        for ticker in selected_stocks:
            weight = st.sidebar.number_input(
                f"{ticker} 입력 비중 (%)",
                min_value=0.0,
                max_value=100.0,
                value=round(100 / len(selected_stocks), 1),
                step=1.0,
                key=f"weight_{ticker}"
            )
            input_weights.append(weight)

        total_weight = sum(input_weights)
        if total_weight == 0:
            st.error("입력 비중의 합계가 0%입니다. 종목별 비중을 입력하세요.")
            st.stop()

        if total_weight != 100:
            st.info(f"입력 비중 합계 {total_weight:.1f}%를 100%로 환산합니다.")

        weight_list = [weight / total_weight for weight in input_weights]

    chart_data = pd.DataFrame(index=selected_prices.index)
    portfolio_value = pd.Series(0.0, index=selected_prices.index)
    stock_return_values = []
    volatility_values = []

    for i, ticker in enumerate(selected_stocks):
        normalized_price = selected_prices[ticker] / selected_prices[ticker].iloc[0] * 100
        chart_data[ticker] = normalized_price

        stock_return = normalized_price.iloc[-1] - 100
        daily_return = selected_prices[ticker].pct_change().dropna()
        annualized_volatility = daily_return.std() * (252 ** 0.5) * 100

        stock_return_values.append(stock_return)
        volatility_values.append(annualized_volatility)

        portfolio_value = portfolio_value + (
            selected_prices[ticker] / selected_prices[ticker].iloc[0]
            * initial_amount
            * weight_list[i]
        )

    benchmark_index = benchmark_prices / benchmark_prices.iloc[0] * 100
    chart_data[BENCHMARK_TICKER] = benchmark_index
    benchmark_daily_return = benchmark_prices.pct_change().dropna()
    benchmark_volatility = benchmark_daily_return.std() * (252 ** 0.5) * 100

    portfolio_index = portfolio_value / initial_amount * 100
    chart_data["가상 포트폴리오"] = portfolio_index
    portfolio_return = portfolio_index.iloc[-1] - 100
    portfolio_daily_return = portfolio_value.pct_change().dropna()
    portfolio_volatility = portfolio_daily_return.std() * (252 ** 0.5) * 100

    st.subheader("분석 결과")
    col1, col2, col3 = st.columns(3)
    col1.metric("가상 포트폴리오 기간 수익률", f"{portfolio_return:.2f}%")
    col2.metric("가상 포트폴리오 연환산 변동성", f"{portfolio_volatility:.2f}%")
    col3.metric("가상 포트폴리오 종료 평가액", f"{portfolio_value.iloc[-1]:,.0f}원")

    st.write(f"분석 구간: {selected_prices.index[0].date()} ~ {selected_prices.index[-1].date()}")

    stock_colors = [
        "#7DA3CA", "#8EBE8B",
        "#B391CD", "#D6A66B",
        "#72BCC8", "#D37E7F",
        "#7391C2", "#C19B91"
    ]
    line_fig = go.Figure()
    for i, ticker in enumerate(selected_stocks):
        line_fig.add_trace(
            go.Scatter(
                x=chart_data.index,
                y=chart_data[ticker],
                mode="lines",
                name=ticker,
                line={"color": stock_colors[i % len(stock_colors)], "width": 1.4},
                opacity=0.65
            )
        )

    line_fig.add_trace(
        go.Scatter(
            x=chart_data.index,
            y=chart_data[BENCHMARK_TICKER],
            mode="lines",
            name=BENCHMARK_TICKER,
            line={"color": BENCHMARK_COLOR, "width": 1.4}
        )
    )
    line_fig.add_trace(
        go.Scatter(
            x=chart_data.index,
            y=chart_data["가상 포트폴리오"],
            mode="lines",
            name="가상 포트폴리오",
            line={"color": PORTFOLIO_COLOR, "width": 4.5}
        )
    )
    line_fig.update_layout(
        title="주가 흐름 비교 (분석 시작일 가격 = 100)",
        xaxis_title="날짜",
        yaxis_title="지수",
        hovermode="x unified",
        legend_title="종목",
        margin={"l": 20, "r": 20, "t": 60, "b": 20}
    )
    st.plotly_chart(line_fig, width="stretch")

    summary = pd.DataFrame(
        {
            "기간 수익률 (%)": stock_return_values,
            "연환산 변동성 (%)": volatility_values,
            "가상 포트폴리오 비중 (%)": [weight * 100 for weight in weight_list]
        },
        index=selected_stocks
    )
    st.dataframe(summary)

    st.subheader("종목·가상 포트폴리오 변동성 비교")
    volatility_labels = selected_stocks + [BENCHMARK_TICKER, "가상 포트폴리오"]
    volatility_values_all = volatility_values + [benchmark_volatility, portfolio_volatility]
    volatility_colors = (
        ["#AAB4C0"] * len(selected_stocks)
        + [BENCHMARK_COLOR, PORTFOLIO_COLOR]
    )

    volatility_fig = go.Figure(
        go.Bar(
            x=volatility_labels,
            y=volatility_values_all,
            marker_color=volatility_colors,
            text=[f"{value:.2f}%" for value in volatility_values_all],
            textposition="outside"
        )
    )
    volatility_fig.update_layout(
        title="연환산 변동성 비교",
        xaxis_title="종목",
        yaxis_title="연환산 변동성 (%)",
        xaxis_tickangle=-30,
        margin={"l": 20, "r": 20, "t": 60, "b": 20}
    )
    st.plotly_chart(volatility_fig, width="stretch")

    csv = summary.to_csv().encode("utf-8")
    st.download_button(
        label="📥 종목별 결과표 CSV 다운로드",
        data=csv,
        file_name="my_portfolio.csv",
        mime="text/csv"
    )

    with st.expander("지표와 가정 설명"):
        st.write("기간 수익률은 분석 기간의 마지막 종가를 첫 종가와 비교해 계산합니다.")
        st.write("연환산 변동성은 일별 수익률의 표준편차에 252(연간 거래일수)의 제곱근을 곱해 계산합니다.")
        st.write("가상 포트폴리오는 최초 투자 비중으로 매수하고 이후 리밸런싱하지 않는 것으로 가정합니다.")
        st.write("종목별 수익률과 포트폴리오 결과는 과거 주가를 이용한 분석값입니다.")


def averaging_calculator():
    st.title("📉 물타기 계산기")
    st.write("목표 평균단가에 도달하기 위한 추가매수 조건을 계산합니다.")
    st.caption("수수료·세금과 실제 호가 단위는 반영하지 않습니다.")
    st.info(
        "현재 보유 자산 정보를 입력하면 추가 매수 시뮬레이션과 목표 평균단가 계산 기능이 표시됩니다."
    )

    st.subheader("현재 보유 자산")
    current_col1, current_col2, current_col3 = st.columns(3)
    current_shares = current_col1.number_input(
        "현재 보유 주식수 (주)", min_value=0, value=0, step=1, key="average_current_shares"
    )
    current_average = current_col2.number_input(
        "현재 평균단가 (원)", min_value=0, value=0, step=100, key="average_current_cost"
    )
    current_price = current_col3.number_input(
        "현재가 (원)", min_value=0, value=0, step=100, key="average_current_price"
    )

    if current_shares <= 0:
        st.warning("현재 보유 주식수를 1주 이상 입력하세요.")
        st.stop()
    if current_average <= 0:
        st.warning("현재 평균단가를 0보다 크게 입력하세요.")
        st.stop()
    if current_price <= 0:
        st.warning("현재가를 0보다 크게 입력하세요.")
        st.stop()

    st.markdown("---")
    st.subheader("추가 매수 시뮬레이션")
    buy_col1, buy_col2 = st.columns(2)
    additional_shares = buy_col1.number_input(
        "추가 매수 수량", min_value=0, value=0, step=1, key="average_additional_shares"
    )
    additional_price = buy_col2.number_input(
        "추가 매수 가격 (원)", min_value=0, value=0, step=100, key="average_additional_price"
    )

    if additional_shares > 0 and additional_price <= 0:
        st.error("추가 매수 수량이 있으면 추가 매수 가격을 0보다 크게 입력하세요.")
        st.stop()

    post_shares = current_shares + additional_shares
    post_average = (
        current_shares * current_average + additional_shares * additional_price
    ) / post_shares
    post_return = (current_price / post_average - 1) * 100
    unrealized_profit = (current_price - post_average) * post_shares

    result_col1, result_col2, result_col3, result_col4 = st.columns(4)
    result_col1.metric("추가 매수 후 주식수", f"{post_shares:,}주")
    result_col2.metric("추가 매수 후 평균단가", f"{post_average:,.2f}원")
    result_col3.metric("현재가 기준 수익률", f"{post_return:.2f}%")
    result_col4.metric("현재가 기준 평가손익", f"{unrealized_profit:,.0f}원")

    st.markdown("---")
    st.subheader("목표 평균단가 계산")

    calculation_method = st.radio(
        "계산 방식",
        ["목표 총 주식수", "현재가 기준"],
        key="average_target_method"
    )

    if calculation_method == "목표 총 주식수":
        st.caption(
            f"목표 총 주식수는 현재 보유량인 "
            f"{current_shares:,}주 이상이어야 합니다."
        )

        target_shares = st.number_input(
            "목표 총 주식수",
            min_value=0,
            value=int(current_shares),
            step=1,
            key="average_target_shares"
        )

        if target_shares == current_shares:
            st.write(
                f"목표 총 주식수가 현재 보유량과 같으면 목표 평균단가는 "
                f"현재 평균단가인 {current_average:,.0f}원과 같아야 합니다."
            )
        elif target_shares > current_shares:
            minimum_target_average = (
                current_shares * current_average / target_shares
            )
            st.write(
                f"목표 평균단가는 {minimum_target_average:,.2f}원보다 커야 "
                "계산된 추가 매수 가격이 양수가 됩니다."
            )

        target_average = st.number_input(
            "목표 평균단가 (원)",
            min_value=1,
            value=int(current_average),
            step=100,
            key="average_target_cost"
        )

        required_shares = target_shares - current_shares

        if required_shares < 0:
            st.warning(
                "목표 주식수가 현재 보유량보다 적습니다. "
                "추가 매수만 계산하므로 목표 총 주식수는 현재 보유량 이상이어야 합니다."
            )
        elif required_shares == 0:
            if target_average == current_average:
                st.success("현재 주식수와 평균단가가 목표와 같아 추가 매수가 필요하지 않습니다.")
            else:
                st.info(
                    "추가 매수 수량이 0주이므로 평균단가를 바꿀 수 없습니다. "
                    "현재 보유량과 다른 목표 평균단가를 원하면 목표 총 주식수를 늘리세요."
                )
        else:
            required_price = (
                target_shares * target_average
                - current_shares * current_average
            ) / required_shares

            if required_price <= 0:
                st.error(
                    "계산된 추가 매수 가격이 0원 이하입니다. "
                    "양(+)의 가격으로는 해당 목표를 만들 수 없습니다."
                )
            else:
                required_cost = required_shares * required_price
                goal_result_col1, goal_result_col2, goal_result_col3 = st.columns(3)
                goal_result_col1.metric(
                    "추가 매수해야 할 수량", f"{required_shares:,}주"
                )
                goal_result_col2.metric(
                    "계산상 추가 매수 가격", f"{required_price:,.2f}원"
                )
                goal_result_col3.metric(
                    "계산상 추가 매수금액", f"{required_cost:,.0f}원"
                )
                st.write(
                    "계산식: 추가 매수 가격 = "
                    "(목표 총 주식수 × 목표 평균단가 − 현재 보유 주식수 × 현재 평균단가)"
                    " ÷ 추가 매수 수량"
                )

    else:
        if current_average > current_price:
            st.caption(
                f"추가 매수 수량을 계산하려면 목표 평균단가는 "
                f"현재가 {current_price:,.0f}원보다 높고, "
                f"현재 평균단가 {current_average:,.0f}원보다 낮아야 합니다. "
                "현재 평균단가와 같으면 추가 매수는 0주이며, 현재가와 같으면 "
                "유한한 수량으로 정확히 도달할 수 없습니다."
            )
        elif current_average < current_price:
            st.write(
                f"입력 범위: 양의 추가 매수 수량을 계산하려면 목표 평균단가는 "
                f"현재 평균단가 {current_average:,.0f}원보다 높고, "
                f"현재가 {current_price:,.0f}원보다 낮아야 합니다. "
                "현재 평균단가와 같으면 추가 매수는 0주이며, 현재가와 같으면 "
                "유한한 수량으로 정확히 도달할 수 없습니다."
            )
        else:
            st.write(
                f"입력 범위: 현재 평균단가와 현재가가 모두 "
                f"{current_average:,.0f}원입니다. 이 가격으로 추가 매수해도 "
                "평균단가는 변하지 않으므로 목표 평균단가는 현재 평균단가와 같아야 합니다."
            )

        target_average = st.number_input(
            "목표 평균단가 (원)",
            min_value=1,
            value=int(current_average),
            step=100,
            key="average_target_cost"
        )

        if target_average == current_average:
            st.success("이미 목표 평균단가에 도달해 있어 추가 매수가 필요하지 않습니다.")
        elif current_average == current_price:
            st.error(
                "현재 평균단가와 현재가가 같습니다. 이 가격으로 추가 매수해도 "
                "평균단가가 바뀌지 않아 다른 목표 평균단가에 도달할 수 없습니다."
            )
        elif target_average == current_price:
            st.error(
                "목표 평균단가가 매수가와 같습니다. 평균단가는 매수가에 가까워질 뿐, "
                "유한한 추가 매수 수량으로 정확히 같아질 수 없습니다."
            )
        elif min(current_average, current_price) < target_average < max(
            current_average, current_price
        ):
            required_shares = (
                current_shares
                * (current_average - target_average)
                / (target_average - current_price)
            )
            required_cost = required_shares * current_price
            post_shares = current_shares + required_shares
            estimated_average = (
                current_shares * current_average
                + required_shares * current_price
            ) / post_shares

            goal_result_col1, goal_result_col2 = st.columns(2)
            goal_result_col1.metric(
                "추가 매수 수량", f"{required_shares:,.2f}주"
            )
            goal_result_col2.metric(
                "현재가 기준 추가 매수금액", f"{required_cost:,.0f}원"
            )

            result_col1, result_col2 = st.columns(2)
            result_col1.metric("매수 후 총 주식수", f"{post_shares:,.2f}주")
            result_col2.metric("계산상 매수 후 평균단가", f"{estimated_average:,.2f}원")

            st.write(
                "계산식: 추가 매수 수량 = "
                "현재 보유 주식수 × (현재 평균단가 − 목표 평균단가)"
                " ÷ (목표 평균단가 − 현재가)"
            )
            st.info(
                "이론상 계산된 수량은 소수점 이하 값이 나올 수 있습니다. "
                "실제 거래 수량으로 조정하면 평균단가도 다시 확인하세요."
            )
        else:
            st.error(
                "현재가로 추가 매수해서는 해당 목표 평균단가에 도달할 수 없습니다. "
                "목표 평균단가는 현재 평균단가와 현재가 사이에 있어야 합니다."
            )

    with st.expander("계산 방법"):
        st.write(
            "목표 총 주식수 지정 방식은 목표 총 주식수와 목표 평균단가를 입력해 "
            "필요한 추가 매수 가격을 계산합니다."
        )
        st.write(
            "현재가 기준 방식은 추가 매수 가격을 현재가로 가정하고, "
            "목표 평균단가에 필요한 추가 매수 수량을 계산합니다."
        )
        st.write(
            "현재가 기준 방식의 추가 매수 수량 = "
            "현재 보유 주식수 × (현재 평균단가 − 목표 평균단가)"
            " ÷ (목표 평균단가 − 현재가)"
        )
        st.write("두 방식 모두 수수료·세금, 실제 호가 단위, 매수 중 가격 변동은 반영하지 않습니다.")

def main():
    st.sidebar.header("📊 기능 선택")
    menu = st.sidebar.radio(
        "메뉴 선택",
        ["주식 비교·가상 포트폴리오", "물타기 계산기"]
    )
    if menu == "물타기 계산기":
        averaging_calculator()
    else:
        portfolio_dashboard()


main()
