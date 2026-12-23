import os

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pinecone import Pinecone, ServerlessSpec

load_dotenv()

gemini = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
pc = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
name = os.environ["PINECONE_INDEX"]

if not pc.has_index(name):
    pc.create_index(
        name=name,
        dimension=768,
        metric="dotproduct",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )

info = pc.describe_index(name)
print("Index:", info.name, info.dimension, info.metric)

emb = gemini.models.embed_content(
    model="gemini-embedding-001",
    contents="hello",
    config=types.EmbedContentConfig(output_dimensionality=768),
)
print("Embedding length:", len(emb.embeddings[0].values))

reply = gemini.models.generate_content(
    model=os.environ["GEMINI_MODEL"], contents="Reply with the word OK."
)
print("LLM:", reply.text)