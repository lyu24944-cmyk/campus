"""
Pydantic v2 请求 / 响应 Schema
"""

from datetime import datetime

from pydantic import BaseModel, Field


# ── 发单请求 ──
class TaskCreate(BaseModel):
    category: str = Field(..., max_length=30, examples=["代拿快递"])
    title: str = Field(..., max_length=100, examples=["帮我去菜鸟驿站拿快递"])
    description: str | None = Field(None, examples=["菜鸟驿站 3 号柜，取件码 1234"])
    price_cent: int = Field(..., gt=0, examples=[500], description="价格，单位：分")
    pickup_location: str | None = Field(None, max_length=200)
    delivery_location: str | None = Field(None, max_length=200)
    deadline: datetime = Field(..., description="ISO-8601 格式截止时间")


# ── 发单响应（旧） ──
class TaskResponse(BaseModel):
    id: int
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 发单响应（新：带定金信息） ──
class TaskCreateResponse(BaseModel):
    id: int
    status: str
    deposit_amount_cent: int = Field(..., description="需支付定金，单位：分")
    deposit_amount_yuan: float = Field(..., description="需支付定金，单位：元")
    created_at: datetime

    model_config = {"from_attributes": True}


# ── 送达请求体（凭证必传） ──
class DeliverBody(BaseModel):
    proof_url: str = Field(..., min_length=1, description="送达凭证图片 URL（必传）")
