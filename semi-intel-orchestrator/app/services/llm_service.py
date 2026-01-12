import os
import asyncio
import json
from datetime import datetime
from typing import List, Dict, Any, Optional

import anthropic
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.core.config import settings
from app.services.mcp_service import MCPToolManager
from app.core.hitl import HITLManager
from app.services.cache_service import CacheService
from app.core.security import PIISanitizer
from opentelemetry import trace

# Initialize Structured Logger
logger = structlog.get_logger()

tracer = trace.get_tracer(__name__)

class AnthropicService:
    def __init__(self):
        self.client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.mcp_manager = MCPToolManager()
        self.hitl = HITLManager()
        self.cache = CacheService()
        
        # Configuration
        self.model = "claude-3-5-sonnet-20241022"
        self.max_tokens = 4000
        self.max_history_msgs = 20 # Keep last 20 turns to prevent context overflow

    def _get_system_prompt(self) -> str:
        """
        Loads the System Persona from disk and injects dynamic variables (Date).
        Falls back to default if file missing.
        """
        try:
            prompt_path = os.path.join(os.getcwd(), "app/core/prompts/system.md")
            if os.path.exists(prompt_path):
                with open(prompt_path, "r") as f:
                    raw_prompt = f.read()
                return raw_prompt.format(current_date=datetime.now().strftime("%Y-%m-%d"))
        except Exception as e:
            logger.warning("system_prompt_load_failed", error=str(e))
        
        return "You are an expert Semiconductor Market Analyst. Use available tools to answer queries."

    def _trim_history(self, history: list) -> list:
        """
        Token Management: Trims conversation history to stay within context window.
        """
        if len(history) > self.max_history_msgs:
            logger.info("context_trimming_triggered", original_count=len(history))
            return history[-self.max_history_msgs:]
        return history

    @retry(
        stop=stop_after_attempt(3), 
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((anthropic.APIConnectionError, anthropic.RateLimitError)),
        reraise=True
    )
    async def _call_claude(self, messages: list, tools: list, system_prompt: str):
        """
        Wrapper for Anthropic API call with Retries and Logging.
        """
        with tracer.start_as_current_span("anthropic_generation") as span:
            span.set_attribute("llm.model", self.model)
            span.set_attribute("llm.input_messages", len(messages))
            try:
                response =  await self.client.messages.create(
                    model=self.model,
                    max_tokens=self.max_tokens,
                    system=system_prompt,
                    tools=tools,
                    messages=messages
                )
                # Log usage metrics
                span.set_attribute("llm.usage.input_tokens", response.usage.input_tokens)
                span.set_attribute("llm.usage.output_tokens", response.usage.output_tokens)
                span.set_attribute("llm.stop_reason", str(response.stop_reason))

                return response
            except Exception as e:
                logger.error("llm_api_failure", error=str(e))
                raise e

    async def _execute_single_tool(self, block) -> Dict[str, Any]:
        """
        Helper to execute a single tool safely and return formatted result.
        """
        tool_name = block.name
        tool_args = block.input
        logger.info("tool_execution_start", tool=tool_name)
        # Create a custom span for Tool Execution
        with tracer.start_as_current_span(f"tool_execution::{tool_name}") as span:
            span.set_attribute("tool.name", tool_name)
            # Be careful logging args if they contain PII, maybe hash them or log keys only
            span.set_attribute("tool.args_keys", list(block.input.keys()))

            try:
                # Execute via MCP Bridge
                result_content = await self.mcp_manager.execute_tool(tool_name, tool_args)
                span.set_attribute("tool.status", "success")
                status = "success"
            except Exception as e:
                logger.error("tool_execution_failed", tool=tool_name, error=str(e))
                result_content = f"Error executing tool: {str(e)}"
                status = "error"
                span.record_exception(e)
                span.set_attribute("tool.status", "error")
            return {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": str(result_content),
                "is_error": status == "error"
            }

    async def run_conversation(self, history: list, new_user_message: str, user_id: str = "system") -> dict:
        """
        The Main Agent Loop:
        Sanitize -> Check Cache -> Plan -> Check HITL -> Execute Tools (Parallel) -> Synthesize.
        """
        log = logger.bind(conversation_id=user_id, event="llm_execution")
        
        # 1. Security: PII Sanitization
        clean_message = PIISanitizer.clean(new_user_message)
        
        # 2. Optimization: Semantic Cache Check
        # (Skip cache if history is long, as context changes meaning)
        if len(history) < 2:
            cached = await self.cache.get_cached_response(clean_message, history)
            if cached:
                log.info("cache_hit")
                return cached

        # 3. Setup Context
        system_prompt = self._get_system_prompt()
        trimmed_history = self._trim_history(history)
        messages = trimmed_history + [{"role": "user", "content": clean_message}]
        
        # Ensure MCP connections are active
        await self.mcp_manager.initialize()
        tools = await self.mcp_manager.get_available_tools()
        
        # 4. First Inference (Planning)
        log.info("sending_request_planning", model=self.model)
        response = await self._call_claude(messages, tools, system_prompt)

        tool_calls_audit = []
        final_content = ""
        pending_action_data = None

        # 5. Handle Tool Use
        if response.stop_reason == "tool_use":
            messages.append({"role": "assistant", "content": response.content})
            
            # Group tools for processing
            tool_blocks = [b for b in response.content if b.type == "tool_use"]
            
            # --- PHASE 4: HITL SAFETY CHECK ---
            # If ANY requested tool is sensitive, we stop the whole turn and ask for approval.
            for block in tool_blocks:
                if self.hitl.is_sensitive(block.name):
                    log.info("hitl_interception_triggered", tool=block.name)
                    
                    action_id = await self.hitl.create_pending_action(user_id, block.name, block.input)
                    
                    return {
                        "content": "I have prepared an action that requires your approval.",
                        "tool_calls": [], 
                        "tokens": response.usage.input_tokens,
                        "pending_action": {
                            "action_id": action_id,
                            "tool_name": block.name,
                            "tool_args": block.input,
                            "message": f"Approval needed to execute: {block.name}"
                        }
                    }
            # ----------------------------------

            # If No HITL triggered, proceed to Execution
            
            # Log intent
            for b in tool_blocks:
                tool_calls_audit.append({"name": b.name, "args": b.input})

            # 6. Optimization: Parallel Tool Execution
            # Execute all non-sensitive tools concurrently
            tasks = [self._execute_single_tool(b) for b in tool_blocks]
            tool_results = await asyncio.gather(*tasks)
            
            # Append results to history
            messages.append({
                "role": "user",
                "content": tool_results
            })

            # 7. Second Inference (Synthesis)
            log.info("sending_request_synthesis")
            final_response = await self._call_claude(messages, tools, system_prompt)
            final_content = final_response.content[0].text
            
            total_tokens = (response.usage.input_tokens + response.usage.output_tokens + 
                            final_response.usage.input_tokens + final_response.usage.output_tokens)
        
        else:
            # Pure text response
            final_content = response.content[0].text
            total_tokens = response.usage.input_tokens + response.usage.output_tokens

        # Construct Result Object
        result_payload = {
            "content": final_content,
            "tool_calls": tool_calls_audit,
            "tokens": total_tokens
        }

        # 8. Optimization: Update Cache
        # Only cache if no tools were used (General Knowledge) to ensure data freshness
        if not tool_calls_audit:
            await self.cache.set_cached_response(clean_message, history, result_payload)

        return result_payload