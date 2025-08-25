from django.db import transaction
from decimal import Decimal
from ...models import Transaction, Wallet

class PaymentService:
    @staticmethod
    @transaction.atomic
    def process_payment(user, payload):
        # Implement payment processing with database transaction
        sender_wallet = Wallet.objects.get(user=user)
        recipient_wallet = Wallet.objects.get(user_id=payload.recipient_id)
        
        if sender_wallet.balance < payload.amount:
            return {'success': False, 'message': 'Insufficient funds'}
        
        sender_wallet.balance -= payload.amount
        recipient_wallet.balance += payload.amount
        
        sender_wallet.save()
        recipient_wallet.save()
        
        transaction = Transaction.objects.create(
            wallet=sender_wallet,
            amount=payload.amount,
            type='DEBIT',
            status='SUCCESS',
            description=payload.description
        )
        
        return {
            'success': True,
            'transaction_id': transaction.id,
            'new_balance': sender_wallet.balance
        }

class TransactionService:
    @staticmethod
    def get_user_transactions(user_id, limit, offset):
        wallet = Wallet.objects.get(user_id=user_id)
        transactions = Transaction.objects.filter(
            wallet=wallet
        ).order_by('-created_at')[offset:offset + limit]
        return transactions