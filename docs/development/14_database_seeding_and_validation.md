# Database Seeding and Validation

Seed order is departments, inactive users/employees, manager and department-manager links, salaries, leave types/balances/requests, tickets, and document metadata. Seed uses one transaction, rolls back on failure, and refuses a database containing users rather than overwriting it.

Validation checks `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, expected counts, and the seeded document set. The machine-readable CLI output is JSON. Run `.\scripts\db_seed.ps1 -Generate`, then `.\scripts\db_validate.ps1`.