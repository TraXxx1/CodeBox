from datetime import datetime
import json
import threading
import sys
from server.database import Database
from rabbitmq.consume import RabbitMQConsumer
import docker
import time
import tempfile
import os
import re

Consumer = RabbitMQConsumer()

    
def get_pending_submission(id):
    db = Database()
    submission = db.fetchone(
        "SELECT id, language, code, stdin FROM submissions WHERE  id = ?",
        (id,)
    )
    return dict(submission) if submission else None


def run_in_docker_python(submission_id, code, stdin):
   
    db = Database()
    client = docker.from_env()
    tmpdir = tempfile.TemporaryDirectory()
    container = None  # initialize here so finally block works

    try:
        # Write user code and input
        file_path = os.path.join(tmpdir.name, "code.py")
        with open(file_path, "w") as f:
            f.write(code)

        input_path = os.path.join(tmpdir.name, "input.txt")
        with open(input_path, "w") as f:
            f.write(stdin)

        command = ["sh", "-c", "python3 /app/code.py < /app/input.txt"]
        start = time.perf_counter()

       
        # Start container (can raise docker.errors.DockerException)
        container = client.containers.run(
            image="python:3.11-alpine",
            command=command,
            volumes={tmpdir.name: {"bind": "/app", "mode": "ro"}},
            detach=True,
            remove=False,
            mem_limit="128m",
            nano_cpus=1_000_000_000,
            network_disabled=True,
        )

        db.execute(
            "UPDATE submissions SET status = 'RUNNING' WHERE id = ?",
            (submission_id,),
        )

        print(json.dumps({"event": "execution_started", "id": submission_id}))


        error = ""
        try:
            result = container.wait(timeout=10)
            exit_code = result.get("StatusCode", -1)
        except Exception:
            # Execution timed out
            error = "Command failed: Time Limit Exceeded"
            print(f"[SubmissionService] {error} (submission {submission_id})")
            print(json.dumps({"event": "execution_timeout", "id": submission_id}))
            container.kill()
            exit_code = -1
        finally:
            end = time.perf_counter()

        
        executionTime = int((end - start) * 1000)
        output = container.logs().decode("utf-8", errors="replace")

        
        if exit_code == 0:
            status = "SUCCESS"
        elif exit_code == -1:
            status = "ERROR"
            executionTime = 0
        else:
            status = "FAILED"
            executionTime = 0

        
        db.execute(
            "UPDATE submissions SET status = ?, output = ?, executionTime = ?, error = ? WHERE id = ?",
            (status, output, executionTime, error, submission_id),
        )

        
        print(f"Submission {submission_id} completed: {status}")
        print(json.dumps({"event": "execution_completed", "id": submission_id, "status": status}))

    except docker.errors.DockerException as e:
        # System-level failure: container failed to start
        print(f"[SubmissionService] Docker error for submission {submission_id}: {e}")
        raise  # Let consumer handle NACK/requeue

    except Exception as e:
        # Unexpected system failure (DB, Python bug, etc.)
        print(f"[SubmissionService] Unexpected error for submission {submission_id}: {e}")
        raise  # Let consumer handle NACK/requeue

    finally:
        try:
            if container:
                container.remove(force=True)
        except Exception:
            pass
        tmpdir.cleanup()

def extract_java_class_name(code):
    match = re.search(r"public\s+class\s+(\w+)", code)
    if match:
        return match.group(1)
    return "Main"


def run_in_docker_java(submission_id, code, stdin):
    db = Database()
    client = docker.from_env()
    tmpdir = tempfile.TemporaryDirectory()

    try:
        class_name = extract_java_class_name(code)
        file_path = os.path.join(tmpdir.name, f"{class_name}.java")

        with open(file_path, "w") as f:
            f.write(code)

        input_path = os.path.join(tmpdir.name, "input.txt")
        with open(input_path, "w") as f:
            f.write(stdin)

        command = [
            "sh",
            "-c",
            f"javac /app/{class_name}.java && java -cp /app {class_name} < /app/input.txt",
        ]
        start = time.perf_counter()

        print(f"Executing submission {submission_id} ...")
        db.execute(
            "UPDATE submissions SET status = 'RUNNING' WHERE id = ?",
            (submission_id,),
        )

        container = client.containers.run(
            image="eclipse-temurin:17-jdk",
            command=command,
            volumes={tmpdir.name: {"bind": "/app", "mode": "rw"}},
            detach=True,
            remove=False,
            mem_limit="256m",
            nano_cpus=1_000_000_000,
            network_disabled=True,
        )
        error = ""
        try:
            result = container.wait(timeout=10)
            exit_code = result.get("StatusCode", -1)
        except Exception as e:
            error = str(e)
            error = "Command failed: Time Limit Exceeded"
            print(f"[SubmissionService] Error: {error}")
            container.kill()
            exit_code = -1
        finally:
            end = time.perf_counter()

        executionTime = int((end - start) * 1000)
        output = container.logs().decode("utf-8", errors="replace")

        if exit_code == 0:
            status = "SUCCESS"
        elif exit_code == -1:
            status = "ERROR"
            executionTime = 0
        else:
            status = "FAILED"
            executionTime = 0

        db.execute(
            "UPDATE submissions SET status = ?, output = ?, executionTime = ?, error = ? WHERE id = ?",
            (status, output, executionTime, error, submission_id),
        )

        print(f"Submission {submission_id} completed: {status}")

    finally:
        try:
            container.remove(force=True)
        except Exception:
            pass
        tmpdir.cleanup()

if __name__ == "__main__":
    Consumer.connect()
    while True:
        Consumer.consume()
        time.sleep(1)