from fastapi import HTTPException, Request


SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def reject_cross_site(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    origin = request.headers.get("origin")
    if origin is not None:
        same_origin = origin.lower() == f"{request.url.scheme}://{request.url.netloc}".lower()
    else:
        same_origin = request.headers.get("sec-fetch-site") != "cross-site"
    if not same_origin:
        raise HTTPException(status_code=403, detail="已拒绝跨站请求。")
