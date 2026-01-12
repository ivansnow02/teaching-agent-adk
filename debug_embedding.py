import os
import sys
from dotenv import load_dotenv
from llama_index.embeddings.dashscope import DashScopeEmbedding

# Load env variables
load_dotenv()


def test_embedding():
    api_key = os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        print("Error: DASHSCOPE_API_KEY not found in environment.")
        return

    print(f"Testing DashScopeEmbedding with key: {api_key[:4]}***{api_key[-4:]}")

    try:
        embed_model = DashScopeEmbedding(
            model_name="text-embedding-v4", dimensions=1024, api_key=api_key
        )
        texts = ["Hello world", "This is a test", "Another document"]
        embeddings = embed_model.get_text_embedding_batch(texts)
        print(f"Success! Batch Embeddings generated. Count: {len(embeddings)}")
        for i, emb in enumerate(embeddings):
            if emb is None:
                print(f"Embedding {i} is None!")
            else:
                print(f"Embedding {i} length: {len(emb)}")
    except Exception as e:
        print(f"Failed to generate embedding: {e}")


if __name__ == "__main__":
    test_embedding()
