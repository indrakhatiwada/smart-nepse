"""add_composite_index_symbol_date_to_market_data_cache

Revision ID: 58b829201096
Revises: 
Create Date: 2026-02-13 00:00:02.226694

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '58b829201096'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create composite index on (symbol, date) for MarketDataCache table
    op.create_index(
        'idx_symbol_date',
        'market_data_cache',
        ['symbol', 'date'],
        unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Drop composite index on (symbol, date) for MarketDataCache table
    op.drop_index('idx_symbol_date', table_name='market_data_cache')
