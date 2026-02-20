from fastapi import FastAPI
from pydantic import BaseModel

# 🔹 Importa suas funções do agent
# from agent import graph, default_config
# from agent_pipeline import load_user_context, guardrail_pre, parse_intent, execute_tools, final_response

notebook = FastAPI(title="School Agent API")
from agent_pipeline import (
    load_user_context,
    guardrail_pre,
    parse_intent,
    execute_tools,
    final_response,
    enforce_student_override
)
# Modelo de request
class MessageRequest(BaseModel):
    user_id: int
    message: str

# ---------------- API Endpoint ---------------- #

@notebook.post("/chat")
def chat(req: MessageRequest):
    # 🔹 sempre inicia com dict
    state = {"user_id": req.user_id, "message": req.message}

    state = load_user_context(state)
    state = guardrail_pre(state)

    if state.get("response"):
        return {"response": state["response"]}

    state = parse_intent(state)
    state = enforce_student_override(state)
    state = execute_tools(state)
    state = final_response(state)

    return {"response": state["response"]}

