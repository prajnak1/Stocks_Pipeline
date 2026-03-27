1. Prerequisites
Before deploying, ensure you have:
AWS account
AWS CLI installed and configured (aws configure)
IAM permissions for:
Lambda
API Gateway
DynamoDB
S3
Secrets Manager
GitHub account (for CI/CD)

2. Create AWS Resources
A. Secrets Manager
Go to AWS Secrets Manager
Create a new secret
Store your API key:
{
  "API_KEY": "your_api_key_here"
}
Name the secret:
stock-movers/api-key
B. DynamoDB Table
Go to DynamoDB
Create a table:
Table name: stocks-movers
Partition key: (your chosen key)
Sort key: date (recommended)
Populate the table with stock data records.

3. Deploy Lambda Function
Go to AWS Lambda
Create a new function (Python 3.x runtime)
Upload your backend code
Attach an IAM role with permissions:
secretsmanager:GetSecretValue
DynamoDB read access
Click Deploy

4. Configure API Gateway
Go to API Gateway
Create a new HTTP or REST API
Connect it to your Lambda function
Enable CORS:
Allow origin: *
Allow methods: GET, OPTIONS
Deploy the API and copy the invoke URL

5. Deploy Frontend (S3)
Go to S3
Create a bucket
Enable static website hosting
Upload frontend files:
index.html
app.js
styles.css
Update your frontend code with the API URL:
const API_URL = "YOUR_API_GATEWAY_URL";
Make the bucket public or use CloudFront if require