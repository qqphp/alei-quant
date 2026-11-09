from fastapi import APIRouter

from ..services.system import health_payload, overview_payload

router = APIRouter(tags=["system"])


@router.get("/health")
def health():
    return health_payload()


@router.get("/overview")
def overview():
    return overview_payload()
