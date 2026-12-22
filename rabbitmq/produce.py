import os
import time

import pika


class RabbitMQProducer:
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
        if (
            self.connection is not None
            and self.connection.is_open
            and self.channel is not None
            and self.channel.is_open
        ):
            return

        credentials = pika.PlainCredentials('guest', 'guest')
        parameters = pika.ConnectionParameters(self.host, self.port, '/', credentials)
        last_error = None
        for attempt in range(3):
            try:
                self.connection = pika.BlockingConnection(parameters)
                self.channel = self.connection.channel()
                self.channel.exchange_declare(exchange=self.exchange, exchange_type='direct', durable=True)
                self.channel.queue_declare(queue=self.queue, durable=True)
                self.channel.queue_bind(
                    exchange=self.exchange,
                    queue=self.queue,
                    routing_key=self.routing_key,
                )
                print("Connected to RabbitMQ")
            except pika.exceptions.AMQPConnectionError as e:
                last_error = e
                if attempt < 2:
                    print(f"Connection failed: {e}. Retrying in 3 seconds...")
                    time.sleep(3)
                continue
            return
        raise ConnectionError("Failed to connect to RabbitMQ after 3 attempts") from last_error


    def publish(self, message):
        if self.channel is None or not self.channel.is_open:
            self.connect()

        try:
            self.channel.basic_publish(exchange=self.exchange, routing_key=self.routing_key, body=message, properties=pika.BasicProperties(
                                delivery_mode = pika.DeliveryMode.Persistent
                            ))
        except pika.exceptions.AMQPError:
            print("channel is closed. reconnecting...")
            self.connect()
            self.channel.basic_publish(exchange=self.exchange, routing_key=self.routing_key, body=message, properties=pika.BasicProperties(
                             delivery_mode = pika.DeliveryMode.Persistent
                          ))
