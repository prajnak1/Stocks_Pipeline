provider "aws" {
  region = "us-east-1"
}

# ---------------------------
# DynamoDB Table
# ---------------------------
resource "aws_dynamodb_table" "stocks_table" {
  name         = "stocks-movers"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "date"

  attribute {
    name = "date"
    type = "S"
  }
}

# ---------------------------
# IAM Role for Lambda
# ---------------------------
resource "aws_iam_role" "lambda_role" {
  name = "lambda_execution_role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17",
    Statement = [{
      Action = "sts:AssumeRole",
      Effect = "Allow",
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })
}

# Basic Lambda logging permissions
resource "aws_iam_role_policy_attachment" "lambda_basic" {
  role       = aws_iam_role.lambda_role.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

# DynamoDB permissions for Lambda
resource "aws_iam_role_policy" "dynamodb_access" {
  name = "lambda-dynamodb-policy"
  role = aws_iam_role.lambda_role.id

  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      {
        Effect = "Allow",
        Action = [
          "dynamodb:PutItem",
          "dynamodb:Scan"
        ],
        Resource = aws_dynamodb_table.stocks_table.arn
      }
    ]
  })
}

# ---------------------------
# Ingestion Lambda
# ---------------------------
resource "aws_lambda_function" "ingestion_lambda" {
  function_name = "stock-ingestion"

  handler = "lambda_function.lambda_handler"
  runtime = "python3.9"

  role = aws_iam_role.lambda_role.arn

  filename = "../backend/ingestion_lambda/function.zip"

}

# ---------------------------
# API Lambda
# ---------------------------
resource "aws_lambda_function" "api_lambda" {
  function_name = "stock-api"

  handler = "lambda_function.lambda_handler"
  runtime = "python3.9"

  role = aws_iam_role.lambda_role.arn

  filename = "../backend/api_lambda/function.zip"
}

# ---------------------------
# EventBridge (Daily Trigger)
# ---------------------------
resource "aws_cloudwatch_event_rule" "daily_trigger" {
  name                = "daily-stock-trigger"
  schedule_expression = "rate(1 day)"
}

resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowExecutionFromEventBridge"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.ingestion_lambda.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.daily_trigger.arn
}

resource "aws_cloudwatch_event_target" "lambda_target" {
  rule      = aws_cloudwatch_event_rule.daily_trigger.name
  target_id = "lambda"
  arn       = aws_lambda_function.ingestion_lambda.arn
}

# ---------------------------
# API Gateway
# ---------------------------
resource "aws_api_gateway_rest_api" "stocks_api" {
  name = "stocks-api"
}

resource "aws_api_gateway_resource" "movers" {
  rest_api_id = aws_api_gateway_rest_api.stocks_api.id
  parent_id   = aws_api_gateway_rest_api.stocks_api.root_resource_id
  path_part   = "movers"
}

resource "aws_api_gateway_method" "get_movers" {
  rest_api_id   = aws_api_gateway_rest_api.stocks_api.id
  resource_id   = aws_api_gateway_resource.movers.id
  http_method   = "GET"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "lambda_integration" {
  rest_api_id             = aws_api_gateway_rest_api.stocks_api.id
  resource_id             = aws_api_gateway_resource.movers.id
  http_method             = aws_api_gateway_method.get_movers.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.api_lambda.invoke_arn
}

resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.api_lambda.function_name
  principal     = "apigateway.amazonaws.com"
}

# ---------------------------
# Deployment (stable)
# ---------------------------
resource "aws_api_gateway_deployment" "deployment" {
  rest_api_id = aws_api_gateway_rest_api.stocks_api.id

  triggers = {
    redeploy = timestamp()
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [
    aws_api_gateway_integration.lambda_integration
  ]
}

resource "aws_api_gateway_stage" "prod" {
  stage_name    = "prod"
  rest_api_id   = aws_api_gateway_rest_api.stocks_api.id
  deployment_id = aws_api_gateway_deployment.deployment.id
}