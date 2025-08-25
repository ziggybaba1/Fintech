from pydantic import BaseModel, condecimal
from decimal import Decimal
from datetime import datetime
from enum import Enum

class PaymentMethod(str, Enum):
    WALLET = 'wallet'
    BANK = 'bank'
    CARD = 'card'

class PaymentRequest(BaseModel):
    amount: condecimal(gt=Decimal('0.00'), max_digits=12, decimal_places=2)
    recipient_id: int
    payment_method: PaymentMethod
    description: str

class PaymentResponse(BaseModel):
    success: bool
    transaction_id: str
    new_balance: Decimal
    message: str

class TransactionResponse(BaseModel):
    id: str
    amount: Decimal
    type: str
    status: str
    description: str
    created_at: datetime