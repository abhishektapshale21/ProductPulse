PRAGMA foreign_keys = ON;
CREATE TABLE customers(
 customer_id TEXT PRIMARY KEY, signup_date TEXT NOT NULL,
 segment TEXT NOT NULL CHECK(segment IN ('Small business','Mid-market','Enterprise')),
 region TEXT NOT NULL, acquisition_channel TEXT NOT NULL
);
CREATE TABLE subscriptions(
 subscription_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL UNIQUE REFERENCES customers(customer_id),
 start_date TEXT NOT NULL, cancel_date TEXT, plan TEXT NOT NULL CHECK(plan IN ('Starter','Growth','Scale')),
 monthly_price REAL NOT NULL CHECK(monthly_price>0), currency TEXT NOT NULL CHECK(currency='USD'),
 CHECK(cancel_date IS NULL OR cancel_date>start_date)
);
CREATE TABLE usage(
 usage_id TEXT PRIMARY KEY, subscription_id TEXT NOT NULL REFERENCES subscriptions(subscription_id),
 observed_date TEXT NOT NULL, sessions INTEGER NOT NULL CHECK(sessions>=0),
 analytics INTEGER NOT NULL CHECK(analytics>=0), automation INTEGER NOT NULL CHECK(automation>=0),
 collaboration INTEGER NOT NULL CHECK(collaboration>=0), integrations INTEGER NOT NULL CHECK(integrations>=0),
 CHECK(sessions=analytics+automation+collaboration+integrations)
);
CREATE UNIQUE INDEX usage_grain ON usage(subscription_id, substr(observed_date,1,7));
CREATE TABLE support(
 ticket_id TEXT PRIMARY KEY, subscription_id TEXT NOT NULL REFERENCES subscriptions(subscription_id),
 created_date TEXT NOT NULL, category TEXT NOT NULL, resolution_hours REAL NOT NULL CHECK(resolution_hours>=0)
);
CREATE TABLE invoices(
 invoice_id TEXT PRIMARY KEY, subscription_id TEXT NOT NULL REFERENCES subscriptions(subscription_id),
 service_month TEXT NOT NULL, invoice_date TEXT NOT NULL, amount REAL NOT NULL CHECK(amount>=0),
 currency TEXT NOT NULL CHECK(currency='USD'), UNIQUE(subscription_id,service_month)
);
CREATE INDEX support_subscription_date ON support(subscription_id,created_date);
CREATE INDEX invoice_month ON invoices(service_month);
