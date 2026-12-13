from decimal import Decimal
from pydantic import AwareDatetime, BaseModel, ConfigDict, EmailStr, Field
from datetime import datetime
from app.models import MandateMode
from app.policy import Outcome

class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    price: Decimal
    category: str
    stock: int
    description: str


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    size: int

class CartItemAdd(BaseModel):
    product_id: int
    quantity: int = Field(1, ge=1, le=20)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=1, le=20)


class CartLine(BaseModel):
    id: int
    product: ProductOut
    quantity: int
    line_total: Decimal


class CartOut(BaseModel):
    items: list[CartLine]
    item_count: int
    total: Decimal

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=64)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str

class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    product_name: str
    unit_price: Decimal
    quantity: int


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    total: Decimal
    created_at: datetime
    items: list[OrderItemOut]

class MandateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    budget: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    allowed_categories: list[str] = Field(min_length=1)
    max_item_price: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=2)
    expires_at: AwareDatetime
    mode: MandateMode = MandateMode.ASK_FIRST


class MandateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    budget: Decimal
    spent: Decimal
    remaining: Decimal
    allowed_categories: list[str]
    max_item_price: Decimal | None
    expires_at: datetime
    mode: MandateMode
    status: str
    effective_status: str
    created_at: datetime
    revoked_at: datetime | None
    key_prefix: str | None

class DecisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    outcome: Outcome
    reasons: list[str]
    total: Decimal

class AgentKeyOut(BaseModel):
    mandate_id: int
    key: str
    key_prefix: str
    warning: str = "Copy this key now. You will never see it again."


class AuditEntryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    mandate_id: int | None
    actor: str
    action: str
    detail: str
    created_at: datetime