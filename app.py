
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

BASE_URL = "http://localhost:8888"
BANK_ID = "nexora-agent-memory"
BANK_URL = f"{BASE_URL}/v1/default/banks/{BANK_ID}"
OLLAMA_URL = "http://localhost:11434/v1/chat/completions"


def get_memories(query):
    try:
        r = requests.post(
            BANK_URL + "/memories/recall",
            json={
                "query": query,
                "budget": "low",
                "tags": ["nexora", "business"]
            },
            timeout=60
        )
        r.raise_for_status()
        data = r.json()

        return [
            item.get("text", item.get("content", str(item)))
            for item in data.get("results", [])
        ]
    except Exception as e:
        print("Memory recall issue:", str(e))
        return []


@app.route("/")
def home():
    return "NEXORA 3D Business Memory AI is Running!"


@app.route("/memory")
def memory():
    memories = get_memories(
        "Customer requirements, business conversations and follow-ups"
    )
    return jsonify({"memories": memories})


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = data.get("question", "").strip()

    if not question:
        return jsonify({"answer": "Please enter a message."})

    # First retrieve relevant past memories
    memories = get_memories(question)

    # Save the new question in Hindsight
    try:
        requests.post(
            BANK_URL + "/memories",
            json={
                "items": [{
                    "content": question,
                    "context": "NEXORA business customer conversation",
                    "tags": ["nexora", "business", "customer"]
                }],
                "async": False
            },
            timeout=45
        )
    except Exception as e:
        print("Memory save issue:", str(e))

    memory_context = "\n".join(memories) if memories else "No relevant memories found."

    system_prompt = f"""
You are NEXORA 3D, a business memory assistant.

Use the following information retrieved from Hindsight as your memory:

{memory_context}

IMPORTANT RULES:
- Answer using the retrieved memories when relevant.
- Never invent customer details, products, concerns or conversations.
- If the memories do not contain the answer, clearly say you do not have that information.
- Do not confuse one customer with another.
- Give simple and useful business answers.
"""

    try:
        r = requests.post(
            OLLAMA_URL,
            json={
                "model": "llama3.2:3b",
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": question}
                ],
                "stream": False,
                "temperature": 0.1
            },
            timeout=90
        )
        r.raise_for_status()
        answer = r.json()["choices"][0]["message"]["content"]

        return jsonify({
            "answer": answer,
            "memory_used": memories
        })

    except Exception as e:
        return jsonify({
            "answer": "AI response error: " + str(e)
        }), 500


if __name__ == "__main__":
    app.run(debug=True)
