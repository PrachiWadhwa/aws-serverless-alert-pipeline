# 🚨 AWS Serverless Alert Pipeline

A production-grade, fully automated alert system built on AWS — monitors EC2 infrastructure and delivers enriched alerts in real-time with **zero servers** and **zero manual steps**.

---

## 📐 Architecture

```
EC2 CPU > 50%
      │
      ▼
┌─────────────────┐
│   CloudWatch    │  Monitors EC2 CPUUtilization metric
│   Alarm         │  Threshold: 50% for 1 minute
└────────┬────────┘
         │ alarm state change
         ▼
┌─────────────────┐
│   EventBridge   │  Rule: EC2-High-CPU-Alert → ALARM state
│   Rule          │  Routes event to Trigger Lambda
└────────┬────────┘
         │ invokes
         ▼
┌─────────────────┐
│  Trigger Lambda │  Python 3.12
│  (alert-trigger)│  Enriches alert: adds severity, timestamp
│                 │  Publishes structured JSON to SNS
└────────┬────────┘
         │ publishes
         ▼
┌─────────────────┐
│   SNS Topic     │  Fan-out to multiple subscribers
│ devops-alerts   │  simultaneously
└────┬────────┬───┘
     │        │
     ▼        ▼
┌────────┐  ┌──────────────────┐
│ Email  │  │   SQS Queue      │
│ Alert  │  │ devops-alert-    │
│   📧   │  │ queue            │
└────────┘  └────────┬─────────┘
                     │ triggers
                     ▼
            ┌─────────────────┐
            │  Worker Lambda  │  Python 3.12
            │ (alert-worker)  │  Parses SQS + SNS JSON layers
            │                 │  Stores alert in DynamoDB
            └────────┬────────┘
                     │ writes
                     ▼
            ┌─────────────────┐     ┌──────────────────┐
            │    DynamoDB     │     │  Dead Letter Queue│
            │   alert-logs   │     │  devops-alert-dlq │
            │  Audit trail   │     │  Safety net after │
            │  forever       │     │  3 failed retries │
            └────────────────┘     └──────────────────┘
```

---

## ⚡ Key Features

- **Fully Serverless** — zero servers to manage, provision, or patch
- **Real-time alerts** — EC2 CPU spike to email delivery in under 60 seconds
- **Fan-out pattern** — one SNS publish reaches email + SQS simultaneously
- **Zero message loss** — DLQ catches failed messages after 3 retries
- **Least privilege IAM** — each Lambda has minimum required permissions only
- **Structured alerts** — enriched JSON with severity, timestamp, region
- **Permanent audit log** — every alert stored in DynamoDB forever
- **₹0 cost** — entirely within AWS free tier

---

## 🛠️ AWS Services Used

| Service | Purpose | Free Tier |
|---|---|---|
| EC2 (t2.micro) | Test instance — CPU stress target | 750 hrs/month |
| CloudWatch | Monitors CPU metric, triggers alarm | 10 alarms free |
| EventBridge | Routes alarm events to Lambda | Free |
| Lambda (×2) | Trigger + Worker functions | 1M requests/month |
| SNS | Fan-out broadcaster | 1M notifications/month |
| SQS | Message queue with retry | 1M requests/month |
| DynamoDB | Permanent alert audit log | 25GB forever |
| IAM | Least privilege roles | Free |

---

## 📁 Project Structure

```
aws-serverless-alert-pipeline/
│
├── lambda/
│   ├── trigger/
│   │   └── lambda_function.py      # Reads CloudWatch event, publishes to SNS
│   └── worker/
│       └── lambda_function.py      # Reads SQS, stores in DynamoDB
│
├── iam/
│   ├── lambda-trigger-role.json    # IAM policy for Trigger Lambda
│   └── lambda-worker-role.json     # IAM policy for Worker Lambda
│
├── eventbridge/
│   └── cloudwatch-to-lambda.json   # EventBridge rule pattern
│
├── screenshots/
│   ├── architecture.png
│   ├── cloudwatch-alarm.png
│   ├── dynamodb-items.png
│   ├── email-alert.png
│   └── lambda-logs.png
│
└── README.md
```

---

## 🔧 Setup Guide

### Prerequisites
- AWS Account (free tier)
- AWS CLI configured
- Python 3.12

### Step 1 — Create SQS Queues

```bash
# Main queue
aws sqs create-queue --queue-name devops-alert-queue

# Dead Letter Queue
aws sqs create-queue --queue-name devops-alert-dlq
```

### Step 2 — Create SNS Topic

```bash
aws sns create-topic --name devops-alerts-standard
```

### Step 3 — Subscribe email to SNS

```bash
aws sns subscribe \
  --topic-arn <YOUR_SNS_TOPIC_ARN> \
  --protocol email \
  --notification-endpoint your-email@gmail.com
```

### Step 4 — Create DynamoDB Table

```bash
aws dynamodb create-table \
  --table-name alert-logs \
  --attribute-definitions AttributeName=alert_id,AttributeType=S \
  --key-schema AttributeName=alert_id,KeyType=HASH \
  --billing-mode PAY_PER_REQUEST
```

### Step 5 — Deploy Lambda Functions

```bash
# Zip and deploy Trigger Lambda
cd lambda/trigger
zip function.zip lambda_function.py
aws lambda create-function \
  --function-name alert-trigger-lambda \
  --runtime python3.12 \
  --handler lambda_function.lambda_handler \
  --zip-file fileb://function.zip \
  --role <TRIGGER_ROLE_ARN>

# Set environment variable
aws lambda update-function-configuration \
  --function-name alert-trigger-lambda \
  --environment Variables={SNS_TOPIC_ARN=<YOUR_SNS_ARN>}
```

### Step 6 — Create CloudWatch Alarm

```bash
aws cloudwatch put-metric-alarm \
  --alarm-name EC2-High-CPU-Alert \
  --metric-name CPUUtilization \
  --namespace AWS/EC2 \
  --dimensions Name=InstanceId,Value=<YOUR_INSTANCE_ID> \
  --period 60 \
  --evaluation-periods 1 \
  --threshold 50 \
  --comparison-operator GreaterThanThreshold \
  --statistic Average
```

### Step 7 — Create EventBridge Rule

```bash
aws events put-rule \
  --name cloudwatch-to-lambda \
  --event-pattern file://eventbridge/cloudwatch-to-lambda.json \
  --state ENABLED
```

---

## 🧪 Testing

### Manual Test (no EC2 needed)

Go to **Lambda Console → alert-trigger-lambda → Test**

Use this test event:

```json
{
  "version": "0",
  "source": "aws.cloudwatch",
  "detail-type": "CloudWatch Alarm State Change",
  "region": "ap-south-1",
  "detail": {
    "alarmName": "EC2-High-CPU-Alert",
    "state": {
      "value": "ALARM",
      "reason": "Threshold Crossed: CPU utilization is 92%"
    }
  }
}
```

### Real Test (EC2 stress)

```bash
# SSH into EC2
# Install stress
sudo yum install stress -y

# Spike CPU for 5 minutes
stress --cpu 2 --timeout 300
```

Expected result in under 60 seconds:
- ✅ Email alert received
- ✅ SQS message processed
- ✅ DynamoDB item created

---

## 📊 DynamoDB Alert Schema

```json
{
  "alert_id":     "sqs-message-id-unique",
  "alarm_name":   "EC2-High-CPU-Alert",
  "alert_type":   "CloudWatch Alarm",
  "state":        "ALARM",
  "severity":     "HIGH",
  "reason":       "CPU utilization 92% exceeded threshold 50%",
  "region":       "ap-south-1",
  "timestamp":    "2026-04-20T10:00:00.000000",
  "processed_at": "2026-04-20T10:00:05.123456"
}
```

---

## 🔐 IAM Roles — Least Privilege

### lambda-trigger-role
```json
{
  "policies": [
    "AWSLambdaBasicExecutionRole",
    "AmazonSNSFullAccess"
  ]
}
```

### lambda-worker-role
```json
{
  "policies": [
    "AWSLambdaBasicExecutionRole",
    "AWSLambdaSQSQueueExecutionRole",
    "AmazonDynamoDBFullAccess"
  ]
}
```

---

## 💡 Key Concepts Demonstrated

**Fan-out Pattern** — One SNS publish reaches email + SQS simultaneously. Adding new consumers requires zero code changes.

**Dead Letter Queue** — Failed messages move to DLQ after 3 retries. Zero data loss guaranteed.

**Least Privilege IAM** — Trigger Lambda cannot touch DynamoDB. Worker Lambda cannot publish to SNS. Minimum blast radius.

**Event-driven Architecture** — Nothing polls. Everything reacts. EC2 spike → automatic response in under 60 seconds.

**Serverless** — No servers to manage. Scales to zero when idle. Costs nothing under free tier.

---

## 📈 Production Improvements

- Add CloudWatch alarm on DLQ — alert when messages fail processing
- Add SNS filter policies — Slack gets HIGH severity, email gets CRITICAL only
- Monitor memory + disk + network (via CloudWatch Agent)
- Add Slack/PagerDuty webhook integration via Lambda
- Multi-region support with EventBridge global endpoints
- Handle OK state — update DynamoDB record with resolution time and duration

---

## 👩‍💻 Author

**Prachi Wadhwa** — DevOps & Cloud Engineer

[![Portfolio](https://img.shields.io/badge/Portfolio-prachi.workplace--profile.in-blue?style=flat-square)](https://prachi.workplace-profile.in)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-prachi--wadhwa-blue?style=flat-square&logo=linkedin)](https://www.linkedin.com/in/prachi-wadhwa)

-