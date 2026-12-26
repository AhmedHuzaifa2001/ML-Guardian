from fastapi import APIRouter
from pydantic import BaseModel

from debugger.ast_scanner import scan_code
from debugger.base import DiagnosticFinding

router = APIRouter(prefix="/api/debugger", tags=["Debugger"])


class ScanRequest(BaseModel):
    code: str


# TODO 1:
# Create a ScanResponse(BaseModel) class with two fields:
#   - total_issues: int
#   - findings: list[DiagnosticFinding]

class ScanResponse(BaseModel):
    total_issues : int
    findings : list[DiagnosticFinding]

@router.post("/scan", response_model=ScanResponse)
def scan_endpoint(payload: ScanRequest) -> ScanResponse:
    # TODO 2:
    # 1. Call scan_code(payload.code) and store the result in a variable.
    # 2. Return ScanResponse(total_issues=..., findings=...).

    result = scan_code(payload.code)
    return ScanResponse(
        total_issues = len(result),
        findings = result
    )

