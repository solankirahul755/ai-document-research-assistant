from app.llm_service import generate_answer

answer = generate_answer(
    "Mean is the average of the given data.",
    "What is mean?"
)

print("\nAI Answer:")
print(answer)