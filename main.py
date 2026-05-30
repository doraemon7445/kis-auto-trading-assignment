from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Dict, Any

import requests


@dataclass
class PriceData:
    date: str
    close: int


class KISAutoTradingBot:
    """
    한국투자증권 KIS Open API를 이용한 자동매매 과제용 예제.

    기본값은 SAMPLE_MODE=1 이므로 실제 API를 호출하지 않고 샘플 데이터로 실행된다.
    실제 KIS Open API를 사용하려면 환경변수에 APP KEY, APP SECRET, 계좌정보를 넣고
    SAMPLE_MODE=0으로 바꾸면 된다.

    안전을 위해 기본값은 DRY_RUN=1이다.
    DRY_RUN=1이면 실제 주문을 보내지 않고 주문 예정 내용만 출력한다.
    """

    def __init__(self) -> None:
        self.sample_mode = os.getenv("SAMPLE_MODE", "1") == "1"
        self.dry_run = os.getenv("DRY_RUN", "1") == "1"

        self.app_key = os.getenv("KIS_APP_KEY", "")
        self.app_secret = os.getenv("KIS_APP_SECRET", "")
        self.account_no = os.getenv("KIS_ACCOUNT_NO", "")
        self.account_product_code = os.getenv("KIS_ACCOUNT_PRODUCT_CODE", "01")

        self.target_symbol = os.getenv("TARGET_SYMBOL", "005930")
        self.max_order_amount = int(os.getenv("MAX_ORDER_AMOUNT", "100000"))

        self.short_window = int(os.getenv("SHORT_WINDOW", "5"))
        self.long_window = int(os.getenv("LONG_WINDOW", "20"))

        self.base_url = "https://openapivts.koreainvestment.com:29443"
        self.access_token = ""

    def get_access_token(self) -> str:
        """
        KIS Open API 접근 토큰 발급.
        SAMPLE_MODE에서는 실제 요청을 보내지 않는다.
        """
        if self.sample_mode:
            return "sample_access_token"

        url = f"{self.base_url}/oauth2/tokenP"
        body = {
            "grant_type": "client_credentials",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
        }

        response = requests.post(url, json=body, timeout=10)
        response.raise_for_status()
        data = response.json()

        self.access_token = data["access_token"]
        return self.access_token

    def get_sample_price_data(self) -> List[PriceData]:
        """
        샘플 주가 데이터.
        실제 API 연결 없이도 자동매매 로직을 확인하기 위해 사용한다.
        """
        closes = [
            70200, 70500, 69900, 71000, 71400,
            71800, 72000, 71900, 72500, 73000,
            73200, 72800, 73500, 73800, 74000,
            74500, 74800, 75200, 75500, 75800,
            76000, 76300, 76800, 77000, 77400,
        ]

        result = []
        for i, close in enumerate(closes, start=1):
            result.append(PriceData(date=f"2026-05-{i:02d}", close=close))
        return result

    def get_price_data_from_kis(self) -> List[PriceData]:
        """
        KIS Open API의 일자별 가격 조회 API를 사용하는 부분.
        실제 제출 환경에서는 SAMPLE_MODE=0일 때 사용된다.
        """
        if not self.access_token:
            self.get_access_token()

        url = f"{self.base_url}/uapi/domestic-stock/v1/quotations/inquire-daily-itemchartprice"

        headers = {
            "authorization": f"Bearer {self.access_token}",
            "appkey": self.app_key,
            "appsecret": self.app_secret,
            "tr_id": "FHKST03010100",
        }

        params = {
            "FID_COND_MRKT_DIV_CODE": "J",
            "FID_INPUT_ISCD": self.target_symbol,
            "FID_INPUT_DATE_1": "20250101",
            "FID_INPUT_DATE_2": "20261231",
            "FID_PERIOD_DIV_CODE": "D",
            "FID_ORG_ADJ_PRC": "0",
        }

        response = requests.get(url, headers=headers, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()

        output = data.get("output2", [])
        prices: List[PriceData] = []

        for item in output:
            date = item.get("stck_bsop_date", "")
            close = int(item.get("stck_clpr", "0"))
            if date and close > 0:
                prices.append(PriceData(date=date, close=close))

        prices.reverse()
        return prices

    def get_price_data(self) -> List[PriceData]:
        if self.sample_mode:
            return self.get_sample_price_data()
        return self.get_price_data_from_kis()

    def moving_average(self, prices: List[int], window: int) -> float:
        if len(prices) < window:
            return 0.0
        return sum(prices[-window:]) / window

    def make_signal(self, price_data: List[PriceData]) -> Dict[str, Any]:
        """
        이동평균 기반 매매 신호 생성.

        단기 이동평균 > 장기 이동평균: BUY
        단기 이동평균 < 장기 이동평균: SELL
        그 외: HOLD
        """
        closes = [item.close for item in price_data]

        short_ma = self.moving_average(closes, self.short_window)
        long_ma = self.moving_average(closes, self.long_window)
        current_price = closes[-1]

        if short_ma == 0 or long_ma == 0:
            signal = "HOLD"
        elif short_ma > long_ma:
            signal = "BUY"
        elif short_ma < long_ma:
            signal = "SELL"
        else:
            signal = "HOLD"

        quantity = self.max_order_amount // current_price

        return {
            "symbol": self.target_symbol,
            "current_price": current_price,
            "short_ma": round(short_ma, 2),
            "long_ma": round(long_ma, 2),
            "signal": signal,
            "quantity": quantity,
        }

    def send_order(self, signal_result: Dict[str, Any]) -> None:
        """
        주문 실행 부분.
        과제용 기본 설정에서는 DRY_RUN=1이므로 실제 주문은 나가지 않는다.
        """
        signal = signal_result["signal"]
        quantity = signal_result["quantity"]

        if signal == "HOLD" or quantity <= 0:
            print("주문 없음: HOLD 상태이거나 주문 가능 수량이 0입니다.")
            return

        if self.dry_run:
            print("[DRY RUN] 실제 주문은 전송하지 않습니다.")
            print(f"[DRY RUN] 종목코드: {signal_result['symbol']}")
            print(f"[DRY RUN] 주문신호: {signal}")
            print(f"[DRY RUN] 주문수량: {quantity}주")
            print(f"[DRY RUN] 기준가격: {signal_result['current_price']}원")
            return

        print("실제 주문 기능은 안전상 과제 코드에서 비활성화했습니다.")
        print("실제 주문을 구현하려면 KIS Open API 주문 엔드포인트와 계좌 정보를 연결해야 합니다.")

    def run(self) -> None:
        print("KIS Open API 자동매매 시스템 실행")
        print("=" * 50)

        if self.sample_mode:
            print("실행 모드: SAMPLE_MODE")
            print("실제 API 호출 없이 샘플 데이터로 전략을 테스트합니다.")
        else:
            print("실행 모드: KIS Open API")
            print("한국투자증권 모의투자 API를 이용합니다.")

        print(f"대상 종목: {self.target_symbol}")
        print(f"최대 주문 금액: {self.max_order_amount}원")
        print(f"DRY_RUN: {self.dry_run}")
        print("-" * 50)

        price_data = self.get_price_data()
        signal_result = self.make_signal(price_data)

        print("전략 판단 결과")
        print(f"현재가: {signal_result['current_price']}원")
        print(f"{self.short_window}일 이동평균: {signal_result['short_ma']}")
        print(f"{self.long_window}일 이동평균: {signal_result['long_ma']}")
        print(f"매매 신호: {signal_result['signal']}")
        print(f"주문 수량: {signal_result['quantity']}주")
        print("-" * 50)

        self.send_order(signal_result)


if __name__ == "__main__":
    bot = KISAutoTradingBot()
    bot.run()
