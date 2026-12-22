CREATE TABLE IF NOT EXISTS submissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL,
    language VARCHAR(20) DEFAULT '',
    stdin TEXT DEFAULT '',
    status VARCHAR(20) NOT NULL,
    output TEXT DEFAULT '',
    error TEXT DEFAULT '',
    executionTime INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    problem_id INTEGER DEFAULT NULL,
    public_id TEXT,
    FOREIGN KEY (problem_id) REFERENCES problems(id)
);

CREATE INDEX IF NOT EXISTS idx_status ON submissions(status);

CREATE TABLE IF NOT EXISTS problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    input TEXT NOT NULL,
    output TEXT NOT NULL,
    difficulty VARCHAR(20) NOT NULL
);


INSERT INTO problems (title, description, input, output, difficulty)
SELECT * FROM (
    SELECT 'Even or Odd',
           'Take a number as input and print "Even" or "Odd".',
           '89',
           'Odd',
           'Easy'

    UNION ALL
    SELECT 'Sum of Two Numbers',
           'Read two numbers and print their sum.',
           '5
7',
           '12',
           'Easy'

    UNION ALL
    SELECT 'Factorial',
           'Read a number and print its factorial.',
           '5',
           '120',
           'Medium'

    UNION ALL
    SELECT 'Palindrome Check',
           'Read a string and print "Yes" if it is a palindrome, "No" otherwise.',
           'radar',
           'Yes',
           'Medium'

    UNION ALL
    SELECT 'Fibonacci',
           'Read n and print the first n Fibonacci numbers.',
           '7',
           '0 1 1 2 3 5 8',
           'Hard'

    UNION ALL
    SELECT 'Average of 3 Numbers',
           'Take 3 numbers from the input and print the average of those numbers.',
           '2
4
9',
           '5',
           'Medium'

    UNION ALL
    SELECT 'Largest of 3 Numbers',
           'Take three numbers as input and print the largest of those three numbers.',
           '234
210
345',
           '345',
           'Easy'

    UNION ALL
    SELECT 'Prime Number or Not',
           'Take a number as input and print yes if it is a prime, no otherwise.',
           '13',
           'yes',
           'Easy'

    UNION ALL
    SELECT 'Hello User',
           'Write a program to scan the name of the user and print Hello <name>.',
           'Peter',
           'Hello Peter',
           'Easy'
)
WHERE NOT EXISTS (SELECT 1 FROM problems);
