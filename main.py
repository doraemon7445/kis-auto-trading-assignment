from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List

try:
    import requests
except ImportError:  # requests가 없어도 샘플 모드는 실행 가능하게 처리
    requests = None


@dataclass
class TradingSignal:
    symbol: str
    current_price: int
    short_ma: float
    long_ma: float
    action: str
    quantity: int
    reason: str


def moving_average(prices: List[int], window: int) -> float:
    """마지막 window개 가격의 단순 이동평균을 계산한다."""
    if window <= 0:
        raise ValueError("window must be positive")
    if len(prices) < window:
        raise ValueError("not enough price data")
    return sum(prices[-window:]) / window


def make_signal(
    symbol: str,
    prices: List[int],
    short_window: int = 5,
    long_window: int = 20,
    max_order_amount: int = 100_000,
) -> TradingSignal:
    """이동평균 교차 전략으로 BUY, SELL, HOLD 신호를 만든다."""
    current_price = prices[-1]
    short_ma = moving_average(prices, short_window)
    long_ma = moving_average(prices, long_window)
    quantity = max(1, max_order_amount // current_price)

    if short_ma > long_ma:
        action = "BUY"
        reason = "단기 이동평균이 장기 이동평균보다 높아 상승 추세로 판단"
    elif short_ma < long_ma:
        action = "SELL"
        reason = "단기 이동평균이 장기 이동평균보다 낮아 하락 추세로 판단"
    else:
        action = "HOLD"
        quantity = 0
        reason = "단기 이동평균과 장기 이동평균이 같아 관망"

    return TradingSignal(
        symbol=symbol,
        current_price=current_price,
        short_ma=short_ma,
        long_ma=long_ma,
        action=action,
        quantity=quantity,
        reason=reason,
    )


def get_sample_prices() -> List[int]:
    """API 없이 실행할 수 있는 샘플 가격 데이터."""
    return [
        72100, 72400, 72000, 72800, 73100,
        73500, 73200, 73800, 74100, 74500,
        74300, 74800, 75200, 75500, 75900,
        76200, 76600, 76300, 76800, 77200,
        77500, 77900, 78200, 78500, 78900,
    ]


def get_kis_access_token(app_key: str, app_secret: str, paper_mode: bool = True) -> str:
    """KIS Open API 접근 토큰을 발급받는다.

    실제 API 호출 예시를 보여주기 위한 함수다. 과제 제출용 기본 실행은 샘플 모드다.
    """
    if requests is None:
        raise RuntimeError("requests package is required for real API mode")

    base_url = "https://openapivts.koreainvestment.com:29443" if paper_mode else "https://openapi.koreainvestment.com:9443"
    url = f"{base_url}/oauth2/tokenP"
    payload = {
        "grant_type": "client_credentials",
        "appkey": app_key,
        "appsecret": app_secret,
    }
    response = requests.post(url, json=payload, timeout=10)
    response.raise_for_status()
    return response.json()["access_token"]


def print_order_plan(signal: TradingSignal, dry_run: bool = True) -> None:
    """주문 계획을 출력한다. DRY_RUN이면 실제 주문은 보내지 않는다."""
    print("\n=== 자동매매 판단 결과 ===")
    print(f"종목코드: {signal.symbol}")
    print(f"현재가: {signal.current_price:,}원")
    print(f"단기 이동평균: {signal.short_ma:,.2f}")
    print(f"장기 이동평균: {signal.long_ma:,.2f}")
    print(f"매매 신호: {signal.action}")
    print(f"주문 수량: {signal.quantity}주")
    print(f"판단 근거: {signal.reason}")

    if dry_run:
        print("\nDRY_RUN=1 상태이므로 실제 주문은 전송하지 않습니다.")
        print("과제 목적상 주문 요청 구조만 출력합니다.")
    else:
        print("\nDRY_RUN=0 상태입니다. 실제 주문 API 연결이 필요한 구간입니다.")


def main() -> None:
    symbol = os.getenv("TARGET_SYMBOL", "005930")
    sample_mode = os.getenv("SAMPLE_MODE", "1") == "1"
    dry_run = os.getenv("DRY_RUN", "1") == "1"
    short_window = int(os.getenv("SHORT_WINDOW", "5"))
    long_window = int(os.getenv("LONG_WINDOW", "20"))
    max_order_amount = int(os.getenv("MAX_ORDER_AMOUNT", "100000"))

    if sample_mode:
        print("SAMPLE_MODE=1: 샘플 가격 데이터로 실행합니다.")
        prices = get_sample_prices()
    else:
        print("SAMPLE_MODE=0: 실제 KIS API 연결 모드입니다.")
        print("이 예제에서는 보안을 위해 실제 키를 코드에 포함하지 않습니다.")
        print("KIS_APP_KEY, KIS_APP_SECRET, KIS_ACCOUNT_NO를 환경변수로 설정해야 합니다.")
        raise NotImplementedError("실제 가격 조회 함수는 KIS API 문서의 TR_ID에 맞춰 연결해야 합니다.")

    signal = make_signal(
        symbol=symbol,
        prices=prices,
        short_window=short_window,
        long_window=long_window,
        max_order_amount=max_order_amount,
    )
    print_order_plan(signal, dry_run=dry_run)


if __name__ == "__main__":
    main()
