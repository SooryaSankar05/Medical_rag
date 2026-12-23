from src.generation.gemini_client import generate_answer


def expand_query(question):

    lowered = question.lower()

    # Definition questions get fixed definition searches
    for prefix in ("what is ", "what are "):
        if lowered.startswith(prefix):
            term = lowered[len(prefix):].replace("?", "").strip()
            return [
                question,
                f"{term} definition",
                f"{term} defined as",
                f"definition of {term}"
            ]

    # For non-definition questions, use Gemini to generate queries
    prompt = f"""
You are a medical search expert.

Generate 3 alternative search queries that would help retrieve relevant medical information.

Rules:
- Keep queries short.
- Focus on different aspects of the question.
- Return only the queries.
- One query per line.

Question:
{question}
"""

    response = generate_answer(prompt)

    if not response:
        return [question]

    return [question] + [
        line.strip() for line in response.split("\n") if line.strip()
    ]
