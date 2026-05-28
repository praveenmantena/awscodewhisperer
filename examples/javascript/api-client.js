/**
 * AWS SDK v3 JavaScript examples using async/await.
 * Covers Lambda invoke, SQS, and SNS with modern patterns.
 */

import {
  LambdaClient,
  InvokeCommand,
  InvokeAsyncCommand,
} from "@aws-sdk/client-lambda";
import {
  SQSClient,
  SendMessageCommand,
  ReceiveMessageCommand,
  DeleteMessageCommand,
  GetQueueAttributesCommand,
} from "@aws-sdk/client-sqs";
import {
  SNSClient,
  PublishCommand,
  ListTopicsCommand,
  CreateTopicCommand,
} from "@aws-sdk/client-sns";

const REGION = process.env.AWS_REGION ?? "us-east-1";

// ---------------------------------------------------------------------------
// Lambda
// ---------------------------------------------------------------------------

const lambdaClient = new LambdaClient({ region: REGION });

/**
 * Invoke a Lambda function synchronously and return the parsed response.
 * @param {string} functionName
 * @param {object} payload
 */
async function invokeLambda(functionName, payload) {
  const command = new InvokeCommand({
    FunctionName: functionName,
    InvocationType: "RequestResponse",
    Payload: JSON.stringify(payload),
  });

  const response = await lambdaClient.send(command);
  const result = JSON.parse(Buffer.from(response.Payload).toString());

  if (response.FunctionError) {
    throw new Error(`Lambda error: ${result.errorMessage}`);
  }

  return result;
}

/**
 * Invoke Lambda asynchronously (fire-and-forget).
 * @param {string} functionName
 * @param {object} payload
 */
async function invokeLambdaAsync(functionName, payload) {
  const command = new InvokeCommand({
    FunctionName: functionName,
    InvocationType: "Event",
    Payload: JSON.stringify(payload),
  });
  await lambdaClient.send(command);
}

// ---------------------------------------------------------------------------
// SQS
// ---------------------------------------------------------------------------

const sqsClient = new SQSClient({ region: REGION });

/**
 * Send a message to an SQS queue.
 * @param {string} queueUrl
 * @param {string|object} body  — objects are JSON-stringified automatically
 * @param {object} [options]
 */
async function sendSQSMessage(queueUrl, body, options = {}) {
  const messageBody = typeof body === "string" ? body : JSON.stringify(body);
  const command = new SendMessageCommand({
    QueueUrl: queueUrl,
    MessageBody: messageBody,
    ...options,
  });
  const result = await sqsClient.send(command);
  return result.MessageId;
}

/**
 * Receive and process messages from SQS.
 * Deletes each message after successful processing.
 * @param {string} queueUrl
 * @param {(msg: object) => Promise<void>} handler
 * @param {number} [maxMessages=10]
 */
async function processMessages(queueUrl, handler, maxMessages = 10) {
  const command = new ReceiveMessageCommand({
    QueueUrl: queueUrl,
    MaxNumberOfMessages: maxMessages,
    WaitTimeSeconds: 20,  // long polling
    MessageAttributeNames: ["All"],
  });

  const response = await sqsClient.send(command);
  const messages = response.Messages ?? [];

  await Promise.all(
    messages.map(async (msg) => {
      try {
        const body = JSON.parse(msg.Body);
        await handler(body);
        // Delete on successful processing
        await sqsClient.send(
          new DeleteMessageCommand({
            QueueUrl: queueUrl,
            ReceiptHandle: msg.ReceiptHandle,
          })
        );
      } catch (err) {
        console.error(`Failed to process message ${msg.MessageId}:`, err);
        // Leave message in queue for retry / DLQ routing
      }
    })
  );

  return messages.length;
}

/**
 * Get queue depth (ApproximateNumberOfMessages).
 */
async function getQueueDepth(queueUrl) {
  const response = await sqsClient.send(
    new GetQueueAttributesCommand({
      QueueUrl: queueUrl,
      AttributeNames: ["ApproximateNumberOfMessages"],
    })
  );
  return parseInt(response.Attributes?.ApproximateNumberOfMessages ?? "0", 10);
}

// ---------------------------------------------------------------------------
// SNS
// ---------------------------------------------------------------------------

const snsClient = new SNSClient({ region: REGION });

/**
 * Publish a message to an SNS topic.
 * @param {string} topicArn
 * @param {string} message
 * @param {string} [subject]
 * @param {object} [messageAttributes]
 */
async function publishToSNS(topicArn, message, subject, messageAttributes) {
  const command = new PublishCommand({
    TopicArn: topicArn,
    Message: message,
    Subject: subject,
    MessageAttributes: messageAttributes,
  });
  const result = await snsClient.send(command);
  return result.MessageId;
}

/**
 * Publish a structured event to SNS (auto-serialises to JSON).
 */
async function publishEvent(topicArn, eventType, payload) {
  const message = JSON.stringify({ eventType, payload, timestamp: Date.now() });
  return publishToSNS(topicArn, message, eventType);
}

/**
 * List all SNS topic ARNs in the account/region.
 */
async function listTopics() {
  const arns = [];
  let nextToken;
  do {
    const response = await snsClient.send(
      new ListTopicsCommand({ NextToken: nextToken })
    );
    arns.push(...(response.Topics?.map((t) => t.TopicArn) ?? []));
    nextToken = response.NextToken;
  } while (nextToken);
  return arns;
}

// ---------------------------------------------------------------------------
// Usage examples
// ---------------------------------------------------------------------------

async function demo() {
  const QUEUE_URL = process.env.SQS_QUEUE_URL;
  const TOPIC_ARN = process.env.SNS_TOPIC_ARN;
  const FUNCTION_NAME = process.env.LAMBDA_FUNCTION_NAME;

  if (QUEUE_URL) {
    const msgId = await sendSQSMessage(QUEUE_URL, { action: "test", value: 42 });
    console.log("Sent SQS message:", msgId);

    const count = await processMessages(QUEUE_URL, async (body) => {
      console.log("Processed:", body);
    });
    console.log(`Processed ${count} messages`);
  }

  if (TOPIC_ARN) {
    const msgId = await publishEvent(TOPIC_ARN, "USER_CREATED", { userId: 123 });
    console.log("SNS message ID:", msgId);
  }

  if (FUNCTION_NAME) {
    const result = await invokeLambda(FUNCTION_NAME, { key: "value" });
    console.log("Lambda result:", result);
  }
}

export {
  invokeLambda,
  invokeLambdaAsync,
  sendSQSMessage,
  processMessages,
  getQueueDepth,
  publishToSNS,
  publishEvent,
  listTopics,
};
