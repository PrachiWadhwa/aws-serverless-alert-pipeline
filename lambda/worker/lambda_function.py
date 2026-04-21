import boto3
import json
from datetime import datetime

# Initialize DynamoDB
dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('alert-logs')

def lambda_handler(event, context):
    
    print(f"Processing {len(event['Records'])} messages from SQS")
    
    processed = 0
    failed = 0
    
    for record in event['Records']:
        try:
            # Parse SQS message body
            body = json.loads(record['body'])
            
            # SNS wraps message in another JSON layer
            # body['Message'] contains our actual alert
            message = json.loads(body['Message'])
            
            print(f"Processing alert: {message.get('alarm_name')} — {message.get('state')}")
            
            # Store alert in DynamoDB
            table.put_item(Item={
                'alert_id':    record['messageId'],
                'alarm_name':  message.get('alarm_name', 'Unknown'),
                'alert_type':  message.get('alert_type', 'CloudWatch Alarm'),
                'state':       message.get('state', 'Unknown'),
                'severity':    message.get('severity', 'UNKNOWN'),
                'reason':      message.get('reason', ''),
                'region':      message.get('region', 'ap-south-1'),
                'timestamp':   message.get('timestamp', datetime.utcnow().isoformat()),
                'processed_at': datetime.utcnow().isoformat(),
                'sqs_message_id': record['messageId']
            })
            
            print(f"Stored in DynamoDB: {record['messageId']}")
            processed += 1
            
        except Exception as e:
            print(f"Failed to process message: {str(e)}")
            failed += 1
            # Raising exception causes SQS to retry
            # After 3 retries → moves to DLQ
            raise e
    
    print(f"Done — processed: {processed}, failed: {failed}")
    
    return {
        "statusCode": 200,
        "processed": processed,
        "failed": failed
    }