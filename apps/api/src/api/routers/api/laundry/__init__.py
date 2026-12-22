from fastapi import HTTPException, params
from mistralai_capabilities.apps.caller import serving_token


def require_caller() -> None:
    if serving_token() is None:
        raise HTTPException(status_code=401, detail="Authentication required")


dependencies: tuple[params.Depends, ...] = (params.Depends(require_caller),)
