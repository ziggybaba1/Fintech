from django.urls import path

from transactions.views import (
    TransactionListView,
    TransferListCreateView,
    WalletTopUpView,
    WalletView,
)

urlpatterns = [
    path("wallets/me/", WalletView.as_view(), name="wallet-me"),
    path("wallets/me/top-up/", WalletTopUpView.as_view(), name="wallet-top-up"),
    path("transactions/", TransactionListView.as_view(), name="transaction-list"),
    path("transfers/", TransferListCreateView.as_view(), name="transfer-list"),
]
