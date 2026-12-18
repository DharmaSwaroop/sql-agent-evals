# Plain LLM call baseline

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

# Golden set and first eval

## Setup
- golden.json: 10 questions, each with hand-checked gold SQL.
  - Clear questions are worded to specify the output columns ("names of the students...").
  - Ambiguous questions (4, 8, 10) keep their original wording and have an evidence hint, not used in this run.
  - Question 9 is unanswerable (no email column), so it has no gold SQL and is skipped for now.
- run_eval.py: runs question_to_sql on each question, runs both the model's SQL and the gold SQL, and compares the results as sets. Row order is ignored, but the columns must match exactly, the same as BIRD's execution accuracy.
- Labels: pass, wrong_result, sql_error, truncated, unanswerable_skipped.

## Baseline result
- **Accuracy: 7/9** (question 9 skipped)
- Failed: questions 4 and 8. Every clearly worded question passed.
- Question 10 passed for a lucky reason: the model assumed "this semester" means "no grade yet," which happens to match my definition in golden.json.

## Error analysis

| Q | Cause 1 | Cause 2 |
|---|---------|---------|
| 4 | Definition: read "taking" as `grade IS NULL`, so it returned nothing | Output shape: returned id + name instead of names only |
| 8 | `LIMIT 1` hid a 4-way tie at 3.5 | Output shape: returned id + name + gpa instead of names only |

The model's grading scale on Q8 (A=4, B=3, C=2, unweighted) matched my definition, so its assumption was fine there. The tie and the output shape caused the failure.

## Token observations
- Input: 289 to 308 tokens per question (mostly the schema).
- The model only used thinking on questions 4, 5, 8, 9, and 10 (the ambiguous or harder ones).
- Clear questions: 18 to 71 output tokens. Ambiguous ones: 158 to 481.
- Ambiguity costs money as well as accuracy: Q8 used about 27x the output tokens of Q1.

## Lessons
1. Each failure had two separate causes: a missing definition and the wrong output shape.
2. A strict metric counts extra columns as wrong, even when a human would accept the answer. Know what your metric actually measures.
3. A pass isn't always a pass for the right reason (Q10).
4. When one file returns a dictionary and another reads it, the keys must match exactly. Print the dictionary once before building on it.

## Prediction for the evidence run (written before running)
- Q4 and Q8 should pass: their hints define the terms and specify the output ("names only," "all students tied").
- Expected accuracy: 9/9.

## Evidence result
- **Accuracy with evidence: 9/9** (baseline: 7/9)
- Questions 4 and 8 changed from wrong_result to pass. No other question changed.
- Prediction confirmed: both baseline failures were missing-knowledge failures (undefined terms plus unspecified output shape), not SQL-ability failures.
- The hints added 40 to 72 input tokens per question, and Q8's output grew from 481 to 595 tokens, so the hint didn't make it think less.
- Caveat: 10 questions and a single run per setup, so this shows a pattern, not a precise measurement.


## Refusal experiment
Change: added "If the question asks for information that is not in the schema,
reply with CANNOT_ANSWER" to the system prompt.

| Q | Baseline | Evidence | Refusal | Refusal + evidence |
|---|----------|----------|---------|--------------------|
| 4 | wrong_result | pass | wrong_result | pass |
| 8 | wrong_result | pass | wrong_result | pass |
| 9 | skipped | skipped | refused_correctly | refused_correctly |
| 10 | pass | pass | **wrong_refusal** | pass |
(Questions 1-3 and 5-7 passed in every run.)

Prediction confirmed: the refusal instruction fixed Q9 but caused a regression
on Q10 ("this semester", no semester column). Adding definitions fixed it.

Finding: Q10's baseline pass was a lucky guess. The refusal instruction made the
model stop guessing, which exposed it. Instructions shift where the model draws
the line between guessing and refusing; clear definitions remove the ambiguity.

Best setup so far: refusal prompt + evidence, 9/9 accuracy and 1/1 refusals.
Caveat: 10 questions, one run each.