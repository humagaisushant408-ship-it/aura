import chromadb, ollama
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")
client = chromadb.Client()
collection = client.create_collection("memory")

facts = [
    "Ninam is a computer science student in South Korea.",
    "Ninam works a night shift at Doya Jjamppong.",
    "IMU is an AI companion robot Ninam is building.",
    "The robot uses InsightFace for face recognition.",
]
collection.add(
    documents=facts,
    embeddings=model.encode(facts).tolist(),
    ids=[str(i) for i in range(len(facts))],
)

print("Talk to IMU (type 'quit' to exit)\n")

while True:
    question = input("You: ")          # YOU type the question
    if question.lower() == "quit":
        break

    q_emb = model.encode(question).tolist()
    results = collection.query(query_embeddings=[q_emb], n_results=2)
    retrieved = "\n".join(results["documents"][0])

    prompt = f"""Answer using only this context.
Context:
{retrieved}

Question: {question}"""

    reply = ollama.chat(model="llama3.2:3b", messages=[{"role": "user", "content": prompt}])
    print("IMU:", reply["message"]["content"], "\n")