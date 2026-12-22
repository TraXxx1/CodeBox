import uuid
import sys
from pathlib import Path

from flask import Flask, jsonify, request, render_template

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from server.database import Database
from server.submission_service import SubmissionService
from server.Problem_service import ProblemService
from rabbitmq.produce import RabbitMQProducer


app = Flask(__name__)

# Global service references
db = Database()
submission_service = SubmissionService(db)
problem_service = ProblemService(db)
Producer = RabbitMQProducer()

@app.route("/")
def home():
    return render_template("main.html")

@app.route("/challenges")
def problems_page():
    return render_template("challenges.html")

@app.route("/editor")
def editor_page():
    return render_template("editor.html")

@app.route("/api/submit", methods=["POST"])
def submit():
    if submission_service is None:
        return jsonify({'error': 'Submission service not available'}), 503
    
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({'error': 'Expected a JSON object'}), 400

    code = data.get("code")
    language = data.get("language")
    stdin = data.get("stdin", "")
    problem_id = data.get("problemId")

    if not isinstance(code, str) or not code.strip():
        return jsonify({'error': 'No code provided'}), 400

    if language not in ("python", "java"):
        return jsonify({'error': 'Unsupported language'}), 400

    if not isinstance(stdin, str):
        return jsonify({'error': 'Input must be a string'}), 400

    if (
        isinstance(problem_id, bool)
        or not isinstance(problem_id, int)
        or problem_id < 0
    ):
        return jsonify({'error': 'No problem ID provided'}), 400

    if problem_id > 0 and problem_service.getProblem(problem_id) is None:
        return jsonify({'error': 'Problem not found'}), 404

    try:
        Producer.connect()
    except ConnectionError as e:
        app.logger.error("RabbitMQ is unavailable: %s", e)
        return jsonify({'error': 'Submission queue unavailable'}), 503
    
    try:
        public_id = str(uuid.uuid4())
        internal_id = submission_service.submitCode(
            language, code, stdin, problem_id, public_id
        )
        Producer.publish(str(internal_id))
        print(f" [x] Published message for submission ID: {internal_id}")

        return jsonify({"submission_id": public_id, "status": "submitted"}), 201
        
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return jsonify({'error': 'Unexpected error', 'details': str(e)}), 500
    

@app.route("/api/result/<uuid:public_id>", methods=["GET"])
def result(public_id):
    if submission_service is None:
        return jsonify({'error': 'Submission service not available'}), 503
    
    try:
        result = submission_service.getResult(str(public_id))
        if result is None:
            return jsonify({'error': 'Invalid submission ID'}), 404
        
        return jsonify({
            "id": result["id"],
            "status": result["status"],
            "output": result["output"],
            "error": result["error"],
            "executionTime": result["executionTime"]
        })
        
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return jsonify({'error': 'Unexpected error', 'details': str(e)}), 500


@app.route("/api/problems", methods=["GET"])
def list_problems():
    if problem_service is None:
        return jsonify({'error': 'Problem service not available'}), 503
    
    try:
        problems = problem_service.listProblems()
        result = []
        for problem in problems:
            result.append({
                "id": problem["id"],
                "title": problem["title"]
            })
        return jsonify(result), 200
        
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return jsonify({'error': 'Unexpected error', 'details': str(e)}), 500
    

@app.route("/api/problems/<int:problem_id>", methods=["GET"])
def get_problem(problem_id):
    if problem_service is None:
        return jsonify({'error': 'Problem service not available'}), 503
    
    try:
        problem = problem_service.getProblem(problem_id)
        if problem is None:
            return jsonify({'error': 'Problem not found'}), 404
        
        return jsonify({
            "id": problem["id"],
            "title": problem["title"],
            "description": problem["description"],
            "input": problem["input"],
            "output": problem["output"],
            "difficulty": problem["difficulty"]
        }), 200
        
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return jsonify({'error': 'Unexpected error', 'details': str(e)}), 500
       

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
    