"""
FastAPI application – AI Chat Agent for Audit Issues.
Provides REST endpoints for the chat interface.
"""

import logging
import uuid
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel

from athena_service import AthenaQueryService
from nl_to_sql_agent import NLToSQLAgent

# ------------------------------------------------------------------
# Logging setup
# ------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# FastAPI app
# ------------------------------------------------------------------
app = FastAPI(
    title="AI Chat Agent – Audit Issues",
    description="Natural language interface for querying audit issue data via Amazon Athena",
    version="1.0.0",
)

# Services
athena = AthenaQueryService()
agent = NLToSQLAgent()

# In-memory chat history (per session)
chat_sessions: dict[str, list] = {}


# ------------------------------------------------------------------
# Pydantic models
# ------------------------------------------------------------------
class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    show_sql: bool = False


class ChatResponse(BaseModel):
    session_id: str
    answer: str
    sql: Optional[str] = None
    data_table: Optional[dict] = None
    timestamp: str


class HealthResponse(BaseModel):
    status: str
    timestamp: str


# ------------------------------------------------------------------
# API Endpoints
# ------------------------------------------------------------------
@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Main chat endpoint.
    Accepts a natural language question, converts to SQL,
    executes against Athena, and returns business insights.
    """
    session_id = request.session_id or str(uuid.uuid4())
    user_message = request.message.strip()

    if not user_message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    logger.info(f"[{session_id}] User: {user_message}")

    # Step 1: Convert NL → SQL
    nl_result = agent.generate_sql(user_message)

    if nl_result.get("type") == "clarification":
        return ChatResponse(
            session_id=session_id,
            answer=nl_result["message"],
            timestamp=datetime.utcnow().isoformat(),
        )

    sql = nl_result.get("sql", "")
    explanation = nl_result.get("explanation", "")
    logger.info(f"[{session_id}] Generated SQL: {sql}")

    # Step 2: Execute against Athena
    query_result = athena.execute_query(sql)

    if not query_result["success"]:
        error_msg = query_result.get("error", "Unknown error")
        logger.error(f"[{session_id}] Athena error: {error_msg}")
        return ChatResponse(
            session_id=session_id,
            answer=f"I encountered an error executing the query: {error_msg}. Please try rephrasing your question.",
            sql=sql,
            timestamp=datetime.utcnow().isoformat(),
        )

    # Step 3: Generate business insight
    insight = agent.generate_insight(
        sql=sql,
        explanation=explanation,
        columns=query_result["columns"],
        rows=query_result["rows"],
        row_count=query_result["row_count"],
    )

    # Build optional data table for frontend rendering
    data_table = None
    if query_result["columns"] and query_result["rows"]:
        data_table = {
            "columns": query_result["columns"],
            "rows": query_result["rows"][:100],
            "total_rows": query_result["row_count"],
        }

    logger.info(f"[{session_id}] Response generated successfully")

    return ChatResponse(
        session_id=session_id,
        answer=insight,
        sql=sql,
        data_table=data_table,
        timestamp=datetime.utcnow().isoformat(),
    )


# ------------------------------------------------------------------
# Serve static frontend
# ------------------------------------------------------------------
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def serve_frontend():
    """Serve the main HTML page."""
    return FileResponse("static/index.html")
