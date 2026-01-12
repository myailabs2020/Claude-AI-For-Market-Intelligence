import asyncio
import logging
from celery import shared_task, current_task
from app.services.mcp_service import MCPToolManager
from app.services.llm_service import AnthropicService

logger = logging.getLogger("worker")

async def _run_deep_research(query: str, task_instance):
    """
    Async implementation with Progress Reporting.
    """
    mcp = MCPToolManager()
    await mcp.initialize()
    llm = AnthropicService()
    
    try:
        # 1. Update State: Searching
        task_instance.update_state(state='PROGRESS', meta={'progress': 10, 'status': 'Gathering Intelligence...'})
        logger.info(f"Worker: Searching for '{query}'")
        
        # Parallel Execution for Speed
        rag_task = mcp.execute_tool("query_knowledge_base", {"query": query, "top_k": 10})
        drive_task = mcp.execute_tool("search_files", {"query": query, "limit": 5})
        
        rag_data, drive_data = await asyncio.gather(rag_task, drive_task)
        
        # 2. Update State: Analyzing
        task_instance.update_state(state='PROGRESS', meta={'progress': 50, 'status': 'Synthesizing Data with Claude...'})
        
        prompt = f"""
        Generate a comprehensive 'Deep Dive Report' based on:
        
        [Internal Knowledge]
        {rag_data}
        
        [Drive Files]
        {drive_data}
        
        Query: {query}
        """
        
        # We manually call Anthropic here to bypass the Agent loop for a direct report generation
        result = await llm.client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=4000,
            messages=[{"role": "user", "content": prompt}]
        )
        
        report_content = result.content[0].text
        
        # 3. Update State: Finalizing
        task_instance.update_state(state='PROGRESS', meta={'progress': 90, 'status': 'Finalizing Report...'})
        
        # In a real app, save this report to the DB or Drive
        # await mcp.execute_tool("save_report", {"filename": f"Report_{query}.md", "content": report_content})

        return {"report": report_content, "sources": len(rag_data) + len(drive_data)}

    except Exception as e:
        logger.error(f"Task Failed: {e}")
        raise e
    finally:
        await mcp.shutdown()

@shared_task(bind=True, name="deep_research_task")
def deep_research_task(self, query: str, report_id: str):
    """
    Celery wrapper with 'bind=True' to access 'self' for state updates.
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_run_deep_research(query, self))
    finally:
        loop.close()