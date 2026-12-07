"""Channel routes: what a release publishes, what the checker says, and what was measured.

`POST /api/channels/report` answers for any sheet the caller hands in; the console's release
builder (Door 2) uses it to show each switch's verdict without running a release. The evidence
is the committed channel audits (results/CHANNEL_AUDIT.md), never this caller's data.
"""

from typing import Any, Dict, List

from fastapi import APIRouter
from pydantic import BaseModel

from synthproof.api import schemas
from synthproof.audit.channels import cached_evidence, channel_report

router = APIRouter()


class ChannelReportRequest(BaseModel):
    sheet: Dict[str, Any]


class ChannelReportResponse(schemas._Strict):
    channels: List[schemas.Channel]
    configurations: int
    sources: List[str]


@router.post("/api/channels/report", response_model=ChannelReportResponse)
def channels_report(req: ChannelReportRequest) -> Dict[str, Any]:
    ev = cached_evidence()
    return {
        "channels": [r.to_dict() for r in channel_report(req.sheet, ev)],
        "configurations": ev["configurations"],
        "sources": ev["sources"],
    }
