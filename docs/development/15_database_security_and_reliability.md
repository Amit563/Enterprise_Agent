# Database Security and Reliability

All ORM access is parameterized. SQLite foreign keys are enabled; WAL permits concurrent readers but still permits only one writer. Keep write transactions short and never run network or model work inside them. Busy timeout is configurable; application-level retry policy for future safe reads remains a service-layer concern.

SQLite has no native row-level security or encryption at rest. Files rely on local user/host permissions; salary records remain separate and are excluded from generated policy documents. Runtime databases, generated data, and backups are ignored by Git. Authorization enforcement is deferred to Phase 4.