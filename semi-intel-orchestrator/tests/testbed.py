import asyncio
import os
from dotenv import load_dotenv
from app.services.llm_service import AnthropicService

# Force load .env for local testing
load_dotenv()

async def test_workflow():
    print("🚀 Starting Steel Thread Test...")
    
    # Check if API Key is present
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        print("❌ Error: ANTHROPIC_API_KEY not found in environment.")
        return

    service = AnthropicService()
    
    # Scenario: User asks a question that REQUIRES a tool
    user_query = "What is the current stock price of NVIDIA (NVDA) and TSMC? Compare them."
    
    print(f"👤 User Query: {user_query}")
    
    try:
        result = await service.run_conversation([], user_query)
        
        print("\n✅ WORKFLOW COMPLETE")
        print("-" * 30)
        print(f"🤖 Response: {result['content']}")
        print(f"🛠️ Tools Used: {result['tool_calls']}")
        print(f"🪙 Tokens: {result['tokens']}")
        print("-" * 30)
        
        # Validation
        if "NVDA" in result["content"] and "950" in result["content"]:
            print("✅ TEST PASSED: Tool data successfully retrieved and synthesized.")
        else:
            print("⚠️ TEST WARNING: Output might rely on training data, not tool data.")
            
    except Exception as e:
        print(f"❌ TEST FAILED: {e}")

if __name__ == "__main__":
    asyncio.run(test_workflow())