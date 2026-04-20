CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE transactions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  external_id TEXT UNIQUE NOT NULL,
  user_id TEXT NOT NULL,
  amount NUMERIC(12,2) NOT NULL,
  currency TEXT NOT NULL DEFAULT 'CAD',
  merchant_id TEXT,
  merchant_name TEXT,
  merchant_category TEXT,
  country TEXT,
  city TEXT,
  ip_address TEXT,
  device_id TEXT,
  payment_method TEXT,
  status TEXT NOT NULL DEFAULT 'pending',
  created_at TIMESTAMPTZ DEFAULT NOW(),
  processed_at TIMESTAMPTZ
);

CREATE TABLE investigations (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  transaction_id UUID REFERENCES transactions(id),
  risk_score NUMERIC(5,4),
  risk_level TEXT,       -- low / medium / high / critical
  anomaly_flags JSONB,
  evidence JSONB,
  reasoning TEXT,
  decision TEXT,         -- clear / monitor / freeze / escalate
  agent_version TEXT,
  created_at TIMESTAMPTZ DEFAULT NOW(),
  reviewed_at TIMESTAMPTZ,
  reviewed_by TEXT,
  override_decision TEXT,
  override_reason TEXT
);

CREATE TABLE audit_log (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  investigation_id UUID,
  transaction_id UUID,
  agent_name TEXT NOT NULL,
  action TEXT NOT NULL,
  input JSONB,
  output JSONB,
  duration_ms INTEGER,
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE users (
  id TEXT PRIMARY KEY,
  kyc_status TEXT DEFAULT 'verified',
  account_age_days INTEGER DEFAULT 0,
  total_transactions INTEGER DEFAULT 0,
  total_flagged INTEGER DEFAULT 0,
  risk_tier TEXT DEFAULT 'standard',
  created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_transactions_user_id ON transactions(user_id);
CREATE INDEX idx_transactions_created_at ON transactions(created_at);
CREATE INDEX idx_investigations_risk_level ON investigations(risk_level);
CREATE INDEX idx_audit_log_investigation_id ON audit_log(investigation_id);
