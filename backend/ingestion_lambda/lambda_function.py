import json
import requests
import time
from datetime import datetime, timedelta
from decimal import Decimal
import boto3

secrets_client = boto3.client("secretsmanager")

def get_api_key():
    response = secrets_client.get_secret_value(
        SecretId="stock-movers/api-key"
    )
    secret = json.loads(response["SecretString"])
    return secret["API_KEY"]
API_KEY = get_api_key()
WATCHLIST = ["AAPL", "MSFT", "GOOGL", "AMZN", "TSLA", "NVDA"]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table("stocks-movers")

BASE_URL = "https://api.massive.com"


def get_last_trading_day():
    date = datetime.now() - timedelta(days=1)
    while date.weekday() >= 5:
        date -= timedelta(days=1)
    return date.strftime("%Y-%m-%d")


def get_stock_data(symbol):
    try:
        url = f"{BASE_URL}/v2/aggs/ticker/{symbol}/prev?apiKey={API_KEY}"
        response = requests.get(url, timeout=5)

        if response.status_code != 200:
            print(f"{symbol} failed: {response.status_code}")
            return None

        return response.json()

    except Exception as e:
        print(f"Request failed for {symbol}: {str(e)}")
        return None

#OHLC: Open, High, Low, Close
def extract_ohlc(data):
    if "results" in data:
        results = data["results"]
        if isinstance(results, list) and len(results) > 0:
            candle = results[0]
            return candle.get("o"), candle.get("c")
    return None, None


def calculate_percent_change(open_price, close_price):
    if open_price is None or close_price is None or open_price == 0:
        return None
    return ((close_price - open_price) / open_price) * 100


def lambda_handler(event, context):
    try:
        print("Lambda started")

        date = get_last_trading_day()
        print(f"Using date: {date}")

        results = []

        # Step 1: Gather data for watchlist
        for stock in WATCHLIST:
            print(f"Fetching {stock}")

            data = get_stock_data(stock)
            #small delay keeps the requests spread out
            time.sleep(0.2)

            if not data:
                continue

            open_price, close_price = extract_ohlc(data)

            if open_price is None or close_price is None:
                continue

            percent_change = calculate_percent_change(open_price, close_price)

            if percent_change is None:
                continue

            results.append({
                "ticker": stock,
                "percent_change": percent_change,
                "closing_price": close_price
            })

        # Step 2: Validate results
        if not results:
            return {
                "statusCode": 200,
                "body": json.dumps({"message": "No valid stock data found"})
            }

        # Step 3: Pick winner (largest absolute move)
        winner = max(results, key=lambda x: abs(x["percent_change"]))

        print(f"Winner: {winner}")

        # Step 4: Store only the winner per day
        table.put_item(
            Item={
                "date": date,
                "ticker": winner["ticker"],
                "percent_change": Decimal(str(winner["percent_change"])),
                "closing_price": Decimal(str(winner["closing_price"]))
            }
        )

        # Step 5: Return response
        return {
            "statusCode": 200,
            "body": json.dumps({
                "date": date,
                "winner": winner
            })
        }

    except Exception as e:
        import traceback
        print("ERROR:", str(e))
        print(traceback.format_exc())

        return {
            "statusCode": 500,
            "body": json.dumps(str(e))
        }