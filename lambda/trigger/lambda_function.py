import boto3
import json
import os
from datetime import datetime

# Initialize SNS client
sns = boto3.client('sns')

def lambda_handler(event, context):
    
    print("Event received:", json.dumps(event))
    
    # Extract alarm details from CloudWatch event
    detail = event.get('detail', {})
    alarm_name = detail.get('alarmName', 'Unknown Alarm')
    state = detail.get('state', {}).get('value', 'Unknown')
    reason = detail.get('state', {}).get('reason', 'No reason provided')
    region = event.get('region', 'ap-south-1')
    
    # Determine severity
    if state == 'ALARM':
        severity = 'HIGH'
    elif state == 'INSUFFICIENT_DATA':
        severity = 'MEDIUM'
    else:
        severity = 'OK'
    
    # Build alert message
    alert = {
        "alert_type": "CloudWatch Alarm",
        "alarm_name": alarm_name,
        "state": state,
        "severity": severity,
        "reason": reason,
        "region": region,
        "timestamp": datetime.utcnow().isoformat(),
        "message": f"Alarm {alarm_name} changed to {state}"
    }
    
    # Get SNS Topic ARN from environment variable
    sns_topic_arn = os.environ['SNS_TOPIC_ARN']
    
    # Publish to SNS
    response = sns.publish(
        TopicArn=sns_topic_arn,
        Message=json.dumps(alert, indent=2),
        Subject=f"AWS Alert: {alarm_name} is {state}",
        MessageAttributes={
            'severity': {
                'DataType': 'String',
                'StringValue': severity
            }
        }
    )
    
    print(f"Published to SNS — MessageId: {response['MessageId']}")
    
    return {
        "statusCode": 200,
        "messageId": response['MessageId'],
        "alarmName": alarm_name,
        "state": state
    }