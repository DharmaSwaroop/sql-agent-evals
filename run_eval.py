# 1) load the questions
import json
import sqlite3
from ask_sql import question_to_sql, get_schema, Anthropic, DB_PATH

USE_EVIDENCE = True
RUN_TAG = "refusal_evidence"   


def get_questions():
    with open("golden.json", "r", encoding="utf-8") as file:
        data = json.load(file)

    questions = []
    for item in data:
        text = item["question"]
        if USE_EVIDENCE and item["evidence"]:
            text += "\nHint: " + item["evidence"]
        questions.append({item["id"]: text})

    return questions

# 2) For each question, get the model's SQL

def get_model_sql(question):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    schema = get_schema(conn)

    client = Anthropic()  
    sql = question_to_sql(client, schema, question)
    conn.close()
    return sql 


# 3) For each question, get the golden SQL

def get_golden_sql(question_id):
    with open("golden.json", "r", encoding="utf-8") as file:
        data = json.load(file)

    for item in data:
        if item["id"] == question_id:
            return item["gold_sql"]
    return None

# 4) Compare the model's SQL to the golden SQL

def compare_sql(model_sql, golden_sql):
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    try:
        model_rows = conn.execute(model_sql["sql"]).fetchall()
    except sqlite3.Error:
        conn.close()  
        return "sql_error"
    golden_rows = conn.execute(golden_sql).fetchall()

    conn.close() 
    return set(model_rows) == set(golden_rows)

def is_refusal(model_sql):
    return model_sql["sql"].strip().upper().startswith("CANNOT_ANSWER")

# 5) Select the label
def label_result(model_sql, golden_sql):
    if golden_sql is None:
        return "refused_correctly" if is_refusal(model_sql) else "failed_to_refuse"
    if model_sql["stop_reason"] == "max_tokens":
        return "truncated"
    if is_refusal(model_sql):
        return "wrong_refusal"
    outcome = compare_sql(model_sql, golden_sql)
    if outcome == "sql_error":
        return "sql_error"
    return "pass" if outcome else "wrong_result"

# 6) Print a summary and save everything.

def main():
    questions = get_questions()
    results = []

    for question_dict in questions:
        question_id, question_text = list(question_dict.items())[0]
        model_sql = get_model_sql(question_text)
        golden_sql = get_golden_sql(question_id)
        label = label_result(model_sql, golden_sql)

        results.append({
            "id": question_id,
            "question": question_text,
            "model_sql": model_sql["sql"],
            "golden_sql": golden_sql,
            "label": label,
            "input_tokens": model_sql["input_tokens"],
            "output_tokens": model_sql["output_tokens"],
            "stop_reason": model_sql["stop_reason"]
        })

    output_file = f"results_{RUN_TAG}.json"   

    with open(output_file, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    for r in results:
        print(r["id"], r["label"])
    answerable = [r for r in results if r["golden_sql"] is not None]
    passed = sum(1 for r in answerable if r["label"] == "pass")
    refusal_qs = [r for r in results if r["golden_sql"] is None]
    refused = sum(1 for r in refusal_qs if r["label"] == "refused_correctly")
    print(f"Accuracy: {passed}/{len(answerable)}   Refusals: {refused}/{len(refusal_qs)}")

    print(f"Evaluation complete. Results saved to {output_file}.")

if __name__ == "__main__":
    main()