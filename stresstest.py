import argparse
import sys
import time

import requests


PENDING_STATUSES = {"PENDING", "RUNNING"}


def parse_args():
    parser = argparse.ArgumentParser(description="Submit and verify a batch of Python jobs.")
    parser.add_argument("--count", type=int, default=50, help="number of submissions")
    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:5000",
        help="CodeBox API base URL",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120,
        help="maximum seconds to wait for all results",
    )
    parser.add_argument(
        "--poll-interval",
        type=float,
        default=1,
        help="seconds to wait between polling rounds",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    if args.count < 1:
        print("--count must be at least 1", file=sys.stderr)
        return 2
    if args.timeout <= 0 or args.poll_interval <= 0:
        print("--timeout and --poll-interval must be positive", file=sys.stderr)
        return 2

    base_url = args.base_url.rstrip("/")
    submissions = {}
    failures = 0

    try:
        with requests.Session() as session:
            for number in range(args.count):
                response = session.post(
                    f"{base_url}/api/submit",
                    json={
                        "code": f"print('Hello,{number}')",
                        "language": "python",
                        "stdin": "",
                        "problemId": 0,
                    },
                    timeout=10,
                )
                response.raise_for_status()
                submission_id = response.json()["submission_id"]
                submissions[submission_id] = number
                print(f"Submitted {number + 1}/{args.count}: {submission_id}")

            pending = set(submissions)
            deadline = time.monotonic() + args.timeout

            while pending and time.monotonic() < deadline:
                for submission_id in tuple(pending):
                    response = session.get(
                        f"{base_url}/api/result/{submission_id}",
                        timeout=10,
                    )
                    response.raise_for_status()
                    result = response.json()
                    if result.get("status") in PENDING_STATUSES:
                        continue

                    number = submissions[submission_id]
                    expected_output = f"Hello,{number}"
                    actual_output = result.get("output", "").strip()
                    if result.get("status") == "SUCCESS" and actual_output == expected_output:
                        print(f"Submission {number}: SUCCESS")
                    else:
                        failures += 1
                        print(
                            f"Submission {number}: FAILED "
                            f"(status={result.get('status')}, output={actual_output!r}, "
                            f"error={result.get('error', '')!r})"
                        )
                    pending.remove(submission_id)

                if pending:
                    time.sleep(args.poll_interval)

            for submission_id in pending:
                failures += 1
                print(
                    f"Submission {submissions[submission_id]}: TIMED OUT "
                    f"(still pending after {args.timeout:g}s)"
                )
    except (requests.RequestException, ValueError, KeyError) as exc:
        print(f"Stress test stopped: {exc}", file=sys.stderr)
        return 1

    completed = args.count - len(pending)
    print(
        f"Finished: {completed}/{args.count} completed, "
        f"{failures} failed or timed out."
    )
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
