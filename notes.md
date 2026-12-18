# Day 1 notes: plain LLM call baseline

## Setup
- Model: claude-haiku-5-5, MAX_TOKENS = 2048 (started at 300, see "Early bug")
- Approach: one LLM call with the schema and question in the prompt, no tools. The generated SQL is run on a read-only connection.
- Database: school.db with 3 tables (students, courses, enrollments), 8 students, 5 courses, 15 enrollments

## Results

| # | Question | Result | Correct? | Failure type | What happened |
|---|----------|--------|----------|--------------|---------------|
| 1 | How many students are there? | 8 | Yes | | |
| 2 | Which students major in CS? | Asha, Chen, Elif, Gopal | Yes | | |
| 3 | What is the average number of credits for CS courses? | 3.0 | Yes | | |
| 4 | Which students are taking Machine Learning? | [] | Ambiguous | Ambiguous intent | Added `AND e.grade IS NULL`, reading "taking" as "in progress" from the schema comment on grade. Five students have ever enrolled (Asha, Ben, Chen, Elif, Gopal); none are in progress. |
| 5 | Who has the most A grades? | Gopal (2) | Yes | | |
| 6 | Which students have a course still in progress? | Chen, Hana | Yes | | |
| 7 | List fourth-year students and the courses they take. | Asha (OS, ML), Farah (Linear Algebra) | Yes | | |
| 8 | Who is the best student? | Asha, 3.5 | Misleading | Unstated assumptions, hidden tie | Invented an A=4, B=3, C=2 scale; `LIMIT 1` hid a 4-way tie at 3.5 (Asha, Ben, Diego, Elif); ignored credits. Credit-weighted, Ben is best (3.57). |
| 9 | What are the students' email addresses? | [] | Model right, system wrong | Refusal lost in pipeline | Model correctly said there is no email column, written as a SQL comment. My code executed the comment and showed an empty result, hiding the refusal. |
| 10 | How many credits is Chen taking this semester? | 3 | Plausible | Unstated assumption, risky matching | No semester column exists; mapped "this semester" to `grade IS NULL` without saying so. Used `LIKE '%Chen%'` instead of an exact match. |

**Early bug:** the first run of question 4 was cut off mid-query at "JOI" (`stop_reason = max_tokens`). The model's thinking used most of the 300-token budget. Raised MAX_TOKENS to 2048 and now print `stop_reason` on every call.

**Summary:** 6 of 7 clear questions correct. Every failure came from ambiguity, unstated assumptions, truncation, or my own pipeline. None came from basic SQL ability on this small database.

## Failure categories
1. **Truncated output:** hit max_tokens, so the SQL was incomplete.
2. **Ambiguous intent:** a question with more than one reasonable meaning ("are taking").
3. **Unstated assumptions / hidden ties:** the model picked a definition or dropped tied rows without saying so.
4. **Risky matching:** `LIKE '%name%'` instead of an exact match.
5. **Refusal lost in pipeline:** the model refused correctly, but my code didn't detect it and showed an empty result.

## Token and cost observations
- Input tokens: about 290 to 297 per call, almost all of it the schema.
- Output tokens: 107 to 510, varying mostly with how long the model thinks. The vague "best student" question used the most (510).
- Thinking tokens count toward max_tokens and cost money, so output tokens are not just the SQL.

## Lessons
1. The model only knows what is in the prompt. A single schema comment changed its answers to two questions.
2. Valid SQL can still return the wrong answer. Only a gold answer catches that.
3. Always check `stop_reason` before trusting output.
4. A response is a list of content blocks (thinking, text, later tool_use). Never assume the first block is text.
5. Without agreed definitions there is no single correct answer to evaluate against. That is why BIRD includes evidence hints.
6. Evaluating an AI system means checking the whole pipeline, not just the model's output.

## Open questions
- (Add your own here.)

## Next
- Day 2: build golden.json, write run_eval.py, and measure the effect of a CANNOT_ANSWER instruction.