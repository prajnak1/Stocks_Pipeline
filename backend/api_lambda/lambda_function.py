import json
from decimal import Decimal
import boto3
import time

REQUEST_TIMES = []
RATE_LIMIT = 5          # max requests
TIME_WINDOW = 10        # seconds

CACHE = None
CACHE_TIMESTAMP = 0
CACHE_TTL = 300        # 5 minutes
secrets_client = boto3.client("secretsmanager")

def get_api_key():
    response = secrets_client.get_secret_value(
        SecretId="stock-movers/api-key"
    )
    secret = json.loads(response["SecretString"])
    return secret["API_KEY"]
API_KEY = get_api_key()
#Creates a high-level DynamoDB service resource.
dynamodb = boto3.resource("dynamodb")
#Refers to a specific DynamoDB table named stocks-movers
table = dynamodb.Table("stocks-movers")

def is_rate_limited():
    global REQUEST_TIMES
    current_time = time.time()

    # Remove old requests outside time window
    REQUEST_TIMES = [t for t in REQUEST_TIMES if current_time - t < TIME_WINDOW]

    if len(REQUEST_TIMES) >= RATE_LIMIT:
        return True

    REQUEST_TIMES.append(current_time)
    return False


def get_cached_data():
    global CACHE, CACHE_TIMESTAMP
    if CACHE and (time.time() - CACHE_TIMESTAMP < CACHE_TTL):
        return CACHE
    return None


def set_cache(data):
    global CACHE, CACHE_TIMESTAMP
    CACHE = data
    CACHE_TIMESTAMP = time.time()

#DynamoDB returns numbers as Decimal objects, not normal Python int or float. 
#Lambda doesn't know how to handle Decimals.
def decimal_to_float(obj):
    if isinstance(obj, list):
        return [decimal_to_float(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: decimal_to_float(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return float(obj)
    return obj


def lambda_handler(event, context):
    try:
        #Rate limiting check
        if is_rate_limited():
            return {
                "statusCode": 429,
                "headers": {
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Content-Type",
                    "Access-Control-Allow-Methods": "GET,OPTIONS",
                    "Cache-Control": "no-store"
                },
                "body": json.dumps({
                    "message": "System is busy. Please try again shortly."
                })
            }

        #Check cache first
        cached = get_cached_data()
        if cached:
            return {
                "statusCode": 200,
                "headers": {
                    "Access-Control-Allow-Origin": "*",
                    "Access-Control-Allow-Headers": "Content-Type",
                    "Access-Control-Allow-Methods": "GET,OPTIONS",
                    "Cache-Control": "max-age=300"
                },
                "body": json.dumps({
                    "results": cached,
                    "cached": True
                })
            }

        #If no cache, fetch from DynamoDB
        response = table.scan()
        items = response.get("Items", [])

        items_sorted = sorted(items, key=lambda x: x["date"], reverse=True)
        last_7 = items_sorted[:7]

        # Store in cache
        set_cache(last_7)

        return {
            "statusCode": 200,
            "headers": {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Allow-Methods": "GET,OPTIONS",
                "Cache-Control": "max-age=300"
            },
            "body": json.dumps({
                "results": decimal_to_float(last_7),
                "cached": False
            })
        }

    except Exception as e:
        return {
            "statusCode": 500,
            "headers": {
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Allow-Methods": "GET,OPTIONS"
            },
            "body": json.dumps(str(e))
        }