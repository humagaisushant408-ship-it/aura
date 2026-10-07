import chromadb
from sentence_transformers import SentenceTransformer

model = SentenceTransformer("all-MiniLM-L6-v2")   # embedding model
client = chromadb.Client()
collection = client.create_collection("memory")

# some facts to remember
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

# ask something
question = "what does the robot use to recognize people?"
q_emb = model.encode(question).tolist()
results = collection.query(query_embeddings=[q_emb], n_results=2)
print(results["documents"])

import ollama

retrieved = "\n".join(results["documents"][0])   # the facts we found

prompt = f"""Answer the question using only this context.
Context:
{retrieved}

Question: {question}"""

reply = ollama.chat(model="llama3.2:3b", messages=[{"role": "user", "content": prompt}])
print(reply["message"]["content"])