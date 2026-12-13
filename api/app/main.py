"""API REST do experimento. O banco e escolhido por DB_BACKEND ("mysql" ou "mongo");
as rotas, a validacao e a serializacao sao identicas nos dois casos.

Execucao local (a partir da pasta api/); no Docker o numero de workers vem de WORKERS:
    $env:DB_BACKEND = "mysql"
    uvicorn app.main:app --host 127.0.0.1 --port 8001
"""
import asyncio
import tracemalloc
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse

from . import config
from .domain import BusinessError, NotFound
from .metrics import Metrics
from .schemas import (OrderCreate, OrderCreated, OrderOut, OrderSummary, StatusChange,
                      StatusChanged)

repo = None
metrics = Metrics()


def build_repository():
    # Importacao tardia: cada instancia carrega apenas o driver do seu banco.
    if config.BACKEND == "mysql":
        from .repositories.mysql_repository import MySQLOrderRepository
        return MySQLOrderRepository()
    if config.BACKEND == "mongo":
        from .repositories.mongo_repository import MongoOrderRepository
        return MongoOrderRepository()
    raise RuntimeError("DB_BACKEND deve ser 'mysql' ou 'mongo'")


@asynccontextmanager
async def lifespan(app):
    global repo
    if config.TRACE_MEMORY:
        tracemalloc.start()
    repo = build_repository()
    await repo.start()
    flusher = asyncio.create_task(metrics.flush_loop())
    yield
    flusher.cancel()
    metrics.flush()
    await repo.stop()


app = FastAPI(title="Benchmark e-commerce", lifespan=lifespan)


@app.exception_handler(NotFound)
async def not_found_handler(request, exc):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(BusinessError)
async def business_error_handler(request, exc):
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.post("/orders", response_model=OrderCreated, status_code=201)
async def create_order(body: OrderCreate):
    return await metrics.run("create_order", repo.create_order(body))


@app.get("/orders/{order_id}", response_model=OrderOut)
async def get_order(order_id: int):
    order = await metrics.run("get_order", repo.get_order(order_id))
    if order is None:
        raise HTTPException(status_code=404, detail="pedido nao encontrado")
    return order


@app.get("/customers/{customer_id}/orders", response_model=list[OrderSummary])
async def list_customer_orders(customer_id: int, limit: int = Query(10, ge=1, le=50)):
    return await metrics.run("list_customer_orders",
                             repo.list_customer_orders(customer_id, limit))


@app.patch("/orders/{order_id}/status", response_model=StatusChanged)
async def update_status(order_id: int, body: StatusChange):
    found = await metrics.run("update_status",
                              repo.update_status(order_id, body.status, body.notes))
    if not found:
        raise HTTPException(status_code=404, detail="pedido nao encontrado")
    return {"order_id": order_id, "status": body.status}


@app.delete("/orders/{order_id}", status_code=204)
async def delete_order(order_id: int):
    found = await metrics.run("delete_order", repo.delete_order(order_id))
    if not found:
        raise HTTPException(status_code=404, detail="pedido nao encontrado")
    return Response(status_code=204)


@app.get("/health")
async def health():
    return {"backend": config.BACKEND, "status": "ok", "workers": config.WORKERS}


@app.get("/_metrics")
async def get_metrics():
    return metrics.summary()


@app.post("/_metrics/reset")
async def reset_metrics():
    metrics.reset()
    return {"status": "reset"}
