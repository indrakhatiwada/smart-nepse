# Database Migrations with Alembic

This directory contains database migration scripts for the NEPSE Comprehensive Financial Platform.

## Overview

Alembic is used to manage database schema changes in a version-controlled manner. Each migration represents a specific change to the database schema.

## Configuration

- **alembic.ini**: Main configuration file (located in project root)
- **env.py**: Migration environment configuration
- **versions/**: Directory containing migration scripts

## Common Commands

### Apply Migrations

Apply all pending migrations to bring the database up to date:

```bash
alembic upgrade head
```

### Create a New Migration

Create a new migration script:

```bash
alembic revision -m "description_of_change"
```

Create a migration with auto-detection of model changes:

```bash
alembic revision --autogenerate -m "description_of_change"
```

### View Migration History

Show current migration version:

```bash
alembic current
```

Show migration history:

```bash
alembic history
```

### Rollback Migrations

Downgrade to a previous migration:

```bash
alembic downgrade -1  # Rollback one migration
alembic downgrade <revision_id>  # Rollback to specific revision
```

## Existing Migrations

### 58b829201096 - Add Composite Index on (symbol, date) to MarketDataCache

**Purpose**: Optimize query performance for market data cache lookups by symbol and date.

**Changes**:
- Adds composite index `idx_symbol_date` on `market_data_cache` table
- Index columns: `symbol`, `date`

**Rationale**: The market data caching feature frequently queries cached data by symbol and date. This composite index significantly improves query performance for these lookups.

## Best Practices

1. **Always test migrations**: Test migrations on a development database before applying to production
2. **Write reversible migrations**: Always implement both `upgrade()` and `downgrade()` functions
3. **Use descriptive names**: Migration names should clearly describe the change
4. **Review auto-generated migrations**: When using `--autogenerate`, always review the generated code
5. **Backup before migration**: Always backup the database before applying migrations in production

## Database URL

The database URL is configured in `alembic.ini`:

```ini
sqlalchemy.url = sqlite:///./nepse_finance.db
```

For production environments, update this to point to your production database.

## Troubleshooting

### Migration fails with "target database is not up to date"

This means there are pending migrations. Run `alembic upgrade head` to apply them.

### Migration fails with "can't locate revision"

This usually means the alembic_version table is out of sync. Check the current version with `alembic current` and verify it matches the migration history.

### Need to reset migrations

If you need to start fresh (development only):

```bash
# Drop the alembic_version table
sqlite3 nepse_finance.db "DROP TABLE IF EXISTS alembic_version;"

# Reapply all migrations
alembic upgrade head
```

## Additional Resources

- [Alembic Documentation](https://alembic.sqlalchemy.org/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)
