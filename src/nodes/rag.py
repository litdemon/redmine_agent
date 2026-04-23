import os
from qdrant_client import QdrantClient
from src.state import AgentState
from dotenv import load_dotenv

load_dotenv()

def rag_node(state: AgentState):
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")
    
    try:
        # For local development with HTTP, suppress API key warning
        # Use verify=False for HTTP connections to avoid SSL warnings
        client = QdrantClient(
            url=qdrant_url, 
            api_key=qdrant_api_key if qdrant_api_key else None,
            prefer_grpc=False,
            verify=False
        )
        
        # Get last user message for search
        last_message = state['messages'][-1].content
        
        # In a real scenario, we would embed the message and search
        # For MVP, we'll simulate a search or just check if collection exists
        collections = client.get_collections().collections
        
        # Placeholder for actual RAG logic
        rag_context = ""
        if collections:
            # result = client.search(...)
            rag_context = "Found relevant historical data in Qdrant (Simulated)."
            
        return {"rag_context": rag_context}
    except Exception as e:
        print(f"RAG Error: {e}")
        return {"rag_context": ""}
