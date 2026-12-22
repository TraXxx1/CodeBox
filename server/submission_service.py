import json
import time

from server.database import Database


class SubmissionService:
    def __init__(self, db: Database):
        self.db = db
        
    def submitCode(self, language, code, stdin, problemId, public_id):
           
        realproblemId = problemId if problemId > 0 else None
        
        cursor = self.db.execute(
            "INSERT INTO submissions (code, language, stdin, status, problem_id, public_id) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (code, language, stdin, "PENDING", realproblemId, public_id),
        )

        submission_id = cursor.lastrowid
        #print(f"[SubmissionService]: {language} Submission {submission_id} received (problem: {realproblemId or 'Playground'})")
        print(json.dumps({
    "event": "submission_created",
    "submission_id": submission_id,
    "problem_id": realproblemId,
    "status": "PENDING",
    "timestamp": time.time()
    }))
            
        return submission_id
    
    def getResult(self, public_id):
        submission = self.db.fetchone(
            "SELECT id, code, language, status, output, error, executionTime "
            "FROM submissions WHERE public_id = ?",
            (public_id,)
        )
 
        return dict(submission) if submission else None 
    
