import os
import time

import pika
import json


class RabbitMQConsumer:
    def __init__(
        self,
        host=None,
        port=None,
        queue="submissions",
        exchange="myexchange",
        routing_key="submission",
    ):
        self.host = host or os.environ.get("RABBITMQ_HOST", "localhost")
        self.port = port or int(os.environ.get("RABBITMQ_PORT", "5672"))
        self.queue = queue
        self.exchange = exchange
        self.routing_key = routing_key
        self.connection = None
        self.channel = None

    def connect(self):
        credentials = pika.PlainCredentials("guest", "guest")
        parameters = pika.ConnectionParameters(self.host, self.port, "/", credentials)
        while True:
            try:
                self.connection = pika.BlockingConnection(parameters)
                self.channel = self.connection.channel()
                self.channel.exchange_declare(
                    exchange=self.exchange, exchange_type="direct", durable=True
                )
                self.channel.queue_declare(queue=self.queue, durable=True)
                self.channel.queue_bind(
                    exchange=self.exchange,
                    queue=self.queue,
                    routing_key=self.routing_key,
                )
                print("Connected to RabbitMQ")
                break
            except pika.exceptions.AMQPConnectionError as e:
                print(f"Connection failed: {e}. Retrying in 3 seconds...")
                time.sleep(3)

    def consume(self):
        if not self.channel:
            self.connect()

        # ✅ Deferred import — runs only when consume() is called,
        # by which point worker.py is fully initialized
        from worker import (
            run_in_docker_java,
            run_in_docker_python,
            get_pending_submission,
        )

        def on_message_received(ch, method, properties, body):
            print(f" [x] Received {body.decode()}")
            id = body.decode()

            #print(json.dumps({"event": "message_received", "id": id}, indent=4))
            print(f" [x] Processing submission ID: {id}")

            try:
                submission = get_pending_submission(id)
            except Exception as e:
                print(f"[SubmissionService] Error retrieving submission {id}: {e}")
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                return

            if not submission:
                print(f"[SubmissionService] No pending submission found for id {id}")
                ch.basic_ack(delivery_tag=method.delivery_tag)
                return

            language = submission.get("language")

            if language == "python":
                try:
                    run_in_docker_python(
                        submission["id"], submission["code"], submission["stdin"]
                    )
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as e:
                    print(
                        f"[SubmissionService] Error running Python submission {submission['id']}: {e}"
                    )
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

            elif language == "java":
                try:
                    run_in_docker_java(
                    submission["id"], submission["code"], submission["stdin"]
                    )
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                except Exception as e:
                    print(
                        f"[SubmissionService] Error running Java submission {submission['id']}: {e}"
                    )
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

            else:
                print(
                    f"[SubmissionService] Unsupported language '{language}' for submission {submission['id']}"
                )
                ch.basic_ack(delivery_tag=method.delivery_tag)

        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(
        queue=self.queue, on_message_callback=on_message_received
        )
        print(" [*] Waiting for messages. To exit press CTRL+C")
        self.channel.start_consuming()
