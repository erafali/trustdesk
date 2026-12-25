
import os
import secrets

from dotenv import load_dotenv
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from fastapi import FastAPI, HTTPException, Path
from pydantic import BaseModel, Field, field_validator

from services.rag import RAGService

from services.ticket_store import get_tickets, resolve_ticket

from fastapi.middleware.cors import CORSMiddleware

from fastapi import Request
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from common.audit import log_audit_event


load_dotenv()

# Create FastAPI application
app = FastAPI(
    title="TrustDesk API",
    description="AI-powered internal employee help desk",
    version="1.0.0"
)

DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8080",
    "http://127.0.0.1:8080",
    "https://thriving-courtesy-production-18fc2107.up.railway.app",
]

configured_origins = [
    origin.strip()
    for origin in os.getenv("TRUSTDESK_CORS_ORIGINS", "").split(",")
    if origin.strip()
]

allowed_origins = list(dict.fromkeys(
    DEFAULT_ALLOWED_ORIGINS + configured_origins
))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

# Configure rate limiting using client IP address
limiter = Limiter(key_func=get_remote_address)

app.state.limiter = limiter

def audit_rate_limit_handler(
    request: Request,
    exc: RateLimitExceeded
):
    log_audit_event(
        "rate_limit_exceeded",
        {
            "endpoint": request.url.path,
            "reason": "Request limit exceeded"
        }
    )

    return _rate_limit_exceeded_handler(request, exc)


app.add_exception_handler(
    RateLimitExceeded,
    audit_rate_limit_handler
)

# Bearer token authentication
security = HTTPBearer(auto_error=False)



def verify_admin(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security)
):
    admin_api_key = os.getenv("ADMIN_API_KEY")

    if not admin_api_key:
        log_audit_event(
            "admin_auth_unavailable",
            {"endpoint": request.url.path}
        )

        raise HTTPException(
            status_code=503,
            detail="Admin authentication is not configured."
        )

    if credentials is None:
        log_audit_event(
            "admin_auth_failed",
            {
                "endpoint": request.url.path,
                "reason": "Missing credentials"
            }
        )

        raise HTTPException(
            status_code=401,
            detail="Authentication required."
        )

    if not secrets.compare_digest(
        credentials.credentials,
        admin_api_key
    ):
        log_audit_event(
            "admin_auth_failed",
            {
                "endpoint": request.url.path,
                "reason": "Invalid credentials"
            }
        )

        raise HTTPException(
            status_code=401,
            detail="Invalid admin credentials."
        )

    return True


# Define the structure of an employee's chat request
class ChatRequest(BaseModel):
    question: str = Field(
        min_length=3,
        max_length=1000,
        description="Employee's question"
    )

    @field_validator("question", mode="before")
    @classmethod
    def validate_question(cls, value):
        if isinstance(value, str):
            value = value.strip()

            if not value:
                raise ValueError("Question cannot be empty.")

        return value


# Keep one RAG service instance for reuse
rag_service = None


# Health check endpoint
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "TrustDesk"
    }


# Employee chat endpoint
@app.post("/chat")
@limiter.limit("10/minute")
def chat(request: Request, chat_request: ChatRequest):
    global rag_service

    try:
        # Initialize RAG service only once
        if rag_service is None:
            rag_service = RAGService()

        # Send question to the RAG pipeline
        result = rag_service.ask(chat_request.question)

        # Record chat result without exposing personal information
        log_audit_event(
            "chat_completed",
            {
                "question": chat_request.question,
                "confidence": result.get("confidence", "unknown"),
                "ticket_required": result.get("ticket_required", False),
                "sources": result.get("sources", [])
            }
        )

        if result.get("ticket_required"):
            log_audit_event(
                "ticket_created",
                {
                    "ticket_id": result.get("ticket_id", "unknown")
                }
            )

        return result



    except Exception:
        import logging
        logging.exception("TrustDesk chat request failed")
        # Do not expose internal errors to employees
        raise HTTPException(
            status_code=503,
            detail="The help desk service is temporarily unavailable. Please try again."
        )



# Admin endpoint: Get all tickets
@app.get("/admin/tickets")
def list_tickets(admin: bool = Depends(verify_admin)):
    try:
        tickets = get_tickets()
        log_audit_event(
            "admin_viewed_tickets",
            {"total_tickets": len(tickets)}
        )
        return {
            "total_tickets": len(tickets),
            "tickets": tickets
        }
    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to retrieve tickets."
        )


# Admin endpoint: Resolve a ticket
@app.patch("/admin/tickets/{ticket_id}/resolve")
def mark_ticket_resolved(
    ticket_id: str = Path(
        ...,
        pattern=r"^TKT-[A-F0-9]{8}$"
    ),
    admin: bool = Depends(verify_admin)
):
    try:
        ticket = resolve_ticket(ticket_id)

        if ticket is None:
            raise HTTPException(
                status_code=404,
                detail="Ticket not found."
            )

        log_audit_event(
            "admin_resolved_ticket",
            {"ticket_id": ticket_id}
        )

        return {
            "message": "Ticket resolved successfully.",
            "ticket": ticket
        }

    except HTTPException:
        raise

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Unable to update ticket."
        )
