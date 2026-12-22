from server.database import Database


class ProblemService:
    def __init__(self, db: Database):
        self.db = db

    def listProblems(self):
        problems = self.db.fetchall("SELECT id, title FROM problems")
    
        result = []
        for problem in problems:
            result.append({
                "id": problem["id"],
                "title": problem["title"],
                "description": "",
                "input": "",
                "output": "",
                "difficulty": ""
            })

        return result
    
    def getProblem(self, problemId):
        problem = self.db.fetchone("SELECT id, title, description, input, output, difficulty FROM problems WHERE id = ?", (problemId,))

        return dict(problem) if problem else None 




