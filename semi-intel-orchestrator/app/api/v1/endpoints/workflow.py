import datetime
from fastapi import APIRouter, Depends, HTTPException, Header
from app.core.hitl import HITLManager
from app.services.mcp_service import MCPToolManager
import structlog
audit_logger = structlog.get_logger("audit")


router = APIRouter()
hitl = HITLManager()
# Note: In prod, inject mcp_manager via dependency injection (app.state)
mcp_manager = MCPToolManager() 

@router.post("/approve/{action_id}")
async def approve_action(
    action_id: str, 
    x_user_id: str = Header(default="default_user"),
    x_user_role: str = Header(default="analyst")
):
    """
    Executes a previously suspended tool call with AUDIT LOGGING.
    """
    # 1. Retrieve
    action = await hitl.retrieve_action(action_id, x_user_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found or expired")

    # 2. Log Audit Event (Before Execution)
    audit_logger.info("hitl_approval_granted", 
        user_id=x_user_id, 
        role=x_user_role,
        action_id=action_id,
        tool=action["tool_name"],
        timestamp=datetime.utcnow().isoformat()
    )

    try:
        # 3. Execute
        await mcp_manager.initialize() 
        result = await mcp_manager.execute_tool(action["tool_name"], action["tool_args"])
        
        # 4. Log Success
        audit_logger.info("hitl_execution_success", action_id=action_id)
        
        # 5. Cleanup
        await hitl.delete_action(action_id)
        
        return {
            "status": "executed", 
            "result": result,
            "audit_logged": True
        }
    except Exception as e:
        audit_logger.error("hitl_execution_failed", action_id=action_id, error=str(e))
        raise HTTPException(status_code=500, detail=f"Execution failed: {str(e)}")

@router.delete("/reject/{action_id}")
async def reject_action(
    action_id: str, 
    x_user_id: str = Header(default="default_user")
):
    """
    Cancels the action.
    """
    await hitl.delete_action(action_id)
    return {"status": "cancelled"}