import sqlite3
import sys

from anthropic import Anthropic

MODEL = "claude-haiku-5-5"  
DB_PATH = "school.db"
MAX_TOKENS = 2048    

SYSTEM_PROMPT = (
    "You translate questions into SQLite SQL. "
    "Return only the SQL query, with no explanation and no markdown."
    "If the question asks for information that is not in the schema, "
    "reply with CANNOT_ANSWER followed by a short reason, instead of SQL."  
)



def get_schema(conn):
    """Read the CREATE TABLE statements from SQLite."""
    rows = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table'").fetchall()
    return "\n\n".join(r[0] for r in rows)


def clean_sql(text):
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("sql"):
            text = text[3:]
    return text.strip()


def question_to_sql(client, schema, question):
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": f"Schema:\n{schema}\n\nQuestion: {question}"}],
    )

    print(f"[tokens] input={response.usage.input_tokens} output={response.usage.output_tokens}")
    print(f"[blocks] {[block.type for block in response.content]}")

    text = "".join(block.text for block in response.content if block.type == "text")
    return {"sql": clean_sql(text), "input_tokens": response.usage.input_tokens, "output_tokens": response.usage.output_tokens, "stop_reason": response.stop_reason}

def main():
    question = " ".join(sys.argv[1:]) or "How many students are there?"

    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    schema = get_schema(conn)

    client = Anthropic()  
    sql = question_to_sql(client, schema, question)
    print(f"[question] {question}")
    print(f"[sql] {sql['sql']}")

    try:
        rows = conn.execute(sql).fetchall()
        print(f"[result] {rows}")
    except sqlite3.Error as e:
        print(f"[error] {e}")   
    finally:
        conn.close()


if __name__ == "__main__":
    main()
