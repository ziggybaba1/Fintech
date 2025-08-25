from ninja import Router
from django.http import HttpRequest
from ...schemas import PaymentRequest, PaymentResponse
from ...services import PaymentService

router = Router(tags=['Payments'])

@router.post('/process', response=PaymentResponse)
def process_payment(request: HttpRequest, payload: PaymentRequest):
    """Process a financial payment with fraud check"""
    user = request.auth
    result = PaymentService.process_payment(user, payload)
    return result