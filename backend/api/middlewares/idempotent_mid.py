import json
from collections.abc import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware


class IdempotentMiddleware(BaseHTTPMiddleware):
    # 幂等中间件。
    # 作用：防止用户重复点击按钮导致同一个新增/修改请求提交两次。
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # 幂等只拦截会改数据的接口；GET 查询不需要幂等号。
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.url.path.startswith("/api/"):
            key = request.headers.get("X-Idempotent-Key")
            if not key:
                return Response(
                    content=json.dumps({"code": 400, "message": "X-Idempotent-Key is required.", "data": None}),
                    media_type="application/json",
                    status_code=400,
                )
            cache_key = f"{request.method}:{request.url.path}:{key}"
            store = getattr(request.app.state, "idempotent_store", None)
            if store is None:
                request.app.state.idempotent_store = {}
                store = request.app.state.idempotent_store
            if cache_key in store:
                # 同一个接口 + 同一个幂等号再次提交，直接返回第一次的结果。
                status_code, headers, body = store[cache_key]
                return Response(content=body, status_code=status_code, headers=headers, media_type="application/json")
            response = await call_next(request)
            body = b""
            async for chunk in response.body_iterator:
                body += chunk
            if response.status_code < 500:
                # 只有非服务端错误才缓存。500 允许用户修复后重新提交。
                store[cache_key] = (
                    response.status_code,
                    {"content-type": response.headers.get("content-type", "application/json")},
                    body,
                )
            return Response(content=body, status_code=response.status_code, headers=dict(response.headers), media_type=response.media_type)
        return await call_next(request)
