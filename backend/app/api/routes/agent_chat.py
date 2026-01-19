# backend/app/api/routes/agent_chat.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Dict, Optional, Any
import logging
import traceback

from vertexai.generative_models import Part
from backend.app.agent.core import get_agent

router = APIRouter()

# Simple in-memory storage for active chat sessions
active_sessions: Dict[str, Any] = {}
# We also need to store the agent instance to access the tools_map
active_agents: Dict[str, Any] = {}

class ChatRequest(BaseModel):
    message: str
    session_id: str
    user_email: Optional[str] = "unknown_user@example.com"

class ChatResponse(BaseModel):
    response: str
    session_id: str

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(request: ChatRequest):
    """
    Interact with the Enterprise IT Support Agent.
    Handles manual function calling loop.
    """
    session_id = request.session_id
    user_input = request.message
    
    try:
        # 1. Retrieve or Create Session
        if session_id not in active_sessions:
            logging.info(f"Starting new chat session for ID: {session_id}")
            agent = get_agent()
            active_agents[session_id] = agent
            active_sessions[session_id] = agent.start_chat()
            
        chat_session = active_sessions[session_id]
        agent_instance = active_agents[session_id]
        
        # 2. Send Message to Agent
        response = chat_session.send_message(user_input)
        
        # 3. Handle Function Calls (Loop)
        # We loop until the model returns text (no function calls)
        # or we hit a safety limit (e.g. 5 turns).
        max_tool_turns = 5
        current_turn = 0
        
        while current_turn < max_tool_turns:
            # Check if the model wants to call a function
            # Accessing candidates[0].function_calls (list of FunctionCall objects)
            # Note: Gemini 1.5 Flash usually does one call at a time, but can do parallel.
            
            # Using the helper method .parts is safer
            function_calls = []
            for part in response.candidates[0].content.parts:
                if part.function_call:
                    function_calls.append(part.function_call)
            
            if not function_calls:
                # No function calls, just text. We are done.
                break
                
            # If we are here, the model requested tool execution.
            logging.info(f"Model requested {len(function_calls)} tool calls.")
            
            tool_responses = []
            
            for tool_call in function_calls:
                fn_name = tool_call.name
                fn_args = dict(tool_call.args)
                
                logging.info(f"Executing tool: {fn_name} with args: {fn_args}")
                
                if fn_name in agent_instance.tools_map:
                    # Execute the Python function
                    try:
                        tool_func = agent_instance.tools_map[fn_name]
                        tool_result_json = tool_func(**fn_args)
                        
                        # Create the response part
                        tool_responses.append(
                            Part.from_function_response(
                                name=fn_name,
                                response={"content": tool_result_json}
                            )
                        )
                    except Exception as e:
                        logging.error(f"Tool execution failed: {e}")
                        tool_responses.append(
                            Part.from_function_response(
                                name=fn_name,
                                response={"error": str(e)}
                            )
                        )
                else:
                    tool_responses.append(
                        Part.from_function_response(
                            name=fn_name,
                            response={"error": f"Unknown tool: {fn_name}"}
                        )
                    )
            
            # Send tool results back to the model
            current_turn += 1
            response = chat_session.send_message(tool_responses)
            
        # 4. Extract Final Text Response
        agent_text = response.text
        
        return ChatResponse(
            response=agent_text,
            session_id=session_id
        )
        
    except Exception as e:
        logging.error(f"Error in chat endpoint: {str(e)}")
        traceback.print_exc() # Print full stack trace to server logs
        raise HTTPException(status_code=500, detail=str(e))