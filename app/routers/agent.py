from fastapi import APIRouter, Depends

from app.deps import get_agent_mandate
from app.models import Mandate
from app.schemas import MandateOut

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.get("/whoami", response_model=MandateOut)
def whoami(mandate: Mandate = Depends(get_agent_mandate)):
    """The agent's door. Send X-Agent-Key and see which slip you are holding."""
    return mandate