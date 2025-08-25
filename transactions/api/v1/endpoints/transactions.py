from ninja import Router
from django.http import HttpRequest
from typing import List
from ...schemas import TransactionResponse
from ...services import TransactionService

router = Router(tags=['Transactions'])

@router.get('/', response=List[TransactionResponse])
def list_transactions(request: HttpRequest, limit: int = 20, offset: int = 0):
    """Get user's transaction history with pagination"""
    user = request.auth
    transactions = TransactionService.get_user_transactions(user.id, limit, offset)
    return transactions