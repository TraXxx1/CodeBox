# CodeBox

CodeBox is a local coding-practice prototype. It provides a browser editor and
sample challenges for Python and Java. Submissions are stored in SQLite,
published to RabbitMQ, and executed by a separate worker in Docker.

> **Safety:** This is a learning project, not a secure public code-execution
> service. Run it only on a trusted local machine. Docker resource limits and
> disabled container networking are useful safeguards, but are not a complete
> security boundary for hostile code.

## How it works

1. The browser sends code, language, standard input, and an optional challenge
   ID to the Flask API.
2. The API stores a `PENDING` submission in SQLite and publishes its database
   ID to RabbitMQ.
3. A worker consumes the message, fetches the submission, and starts a
   short-lived Docker container for Python or Java.
4. The worker stores the output and final status in SQLite.
5. The browser polls the API using a public submission ID until execution ends.

The challenge examples are for reference; the application does not
automatically compare a submission's output with the expected answer.

## Requirements

- Python 3.10 or newer
- Docker Engine running locally
- RabbitMQ (the commands below run it in Docker)

The worker pulls the Python and Java execution images from Docker Hub the first
time each language is used.

## Run locally

Run all commands from the project directory.

1. Create a Python environment and install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

2. Start RabbitMQ:

   ```bash
   docker run -d --name codesandbox-rabbitmq --user 999:999 \
     -p 127.0.0.1:5672:5672 -p 127.0.0.1:15672:15672 rabbitmq:3-management
   ```

   If the container already exists, use `docker start codesandbox-rabbitmq`.

3. In a second terminal, start the API:

   ```bash
   source .venv/bin/activate
   python -m server.api
   ```

4. In a third terminal, start a worker:

   ```bash
   source .venv/bin/activate
   python worker.py
   ```

5. Open <http://127.0.0.1:5000>. Choose **Challenges** or **Editor**, select
   Python or Java, enter any standard input your program needs, and click
   **Run**.

The first submission in each language may take longer while Docker downloads
its execution image. Start RabbitMQ and at least one worker before submitting.
To stop RabbitMQ, run `docker stop codesandbox-rabbitmq`.

The broker defaults to `localhost:5672`. To use another host or port, set
`RABBITMQ_HOST` and/or `RABBITMQ_PORT` in both the API and worker terminals
before starting them.

## Tests

Run the API and database smoke tests without RabbitMQ or Docker:

```bash
source .venv/bin/activate
python -m unittest discover -s tests -v
```

Tests use a temporary SQLite database. To choose a database location when
running the application, set `CODESANDBOX_DB` to a file path; otherwise the
app uses `codesandbox.db` in the project directory.

## Known limitations

- Challenges are not automatically graded against expected output.
- SQLite is intended for local development and modest workloads.
- The worker retries infrastructure failures by requeuing messages; it has no
  dead-letter queue or retry limit.
- Public hosting is intentionally unsupported. Do not expose this service to
  untrusted users.
