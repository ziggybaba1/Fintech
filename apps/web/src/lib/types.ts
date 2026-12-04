export type User = {
  id: number;
  email: string;
  first_name: string;
  last_name: string;
  phone_number: string | null;
  risk_level: string;
  is_verified: boolean;
  created_at: string;
};

export type Wallet = {
  id: number;
  balance: string;
  currency: string;
  is_active: boolean;
  updated_at: string;
};

export type LedgerEntry = {
  id: string;
  reference: string;
  amount: string;
  currency: string;
  transaction_type: "debit" | "credit" | "transfer" | "settlement" | "fee" | "reversal";
  direction: string;
  status: "pending" | "success" | "failed" | "processing" | "reversed";
  balance_before: string;
  balance_after: string;
  description: string;
  created_at: string;
};

export type Transfer = {
  id: number;
  reference: string;
  sender_email: string;
  receiver_email: string;
  amount: string;
  sender_currency: string;
  receiver_currency: string;
  status: string;
  created_at: string;
};

export type TokenPair = {
  access: string;
  refresh: string;
};

export type AuthResponse = {
  user: User;
  tokens: TokenPair;
};

export type Paginated<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export type RegisterInput = {
  email: string;
  password: string;
  password_confirm: string;
  first_name?: string;
  last_name?: string;
  terms_accepted: boolean;
};

export type TransferInput = {
  recipient_email: string;
  amount: string;
  description?: string;
};
