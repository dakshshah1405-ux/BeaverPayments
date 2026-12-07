"""SASA: event tags, revenue, vendor bills, payments

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06 18:59:28.563829
"""
from alembic import op
import sqlalchemy as sa
import app.models


revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('event_tags',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('org_id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=120), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('event_date', sa.Date(), nullable=True),
    sa.Column('semester', sa.String(length=20), nullable=True),
    sa.Column('planned_cents', sa.Integer(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('created_by', sa.Integer(), nullable=True),
    sa.Column('created_at', app.models.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], ),
    sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('org_id', 'name', name='uq_event_tags_org_name')
    )
    op.create_table('revenue',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('org_id', sa.Integer(), nullable=False),
    sa.Column('event_id', sa.Integer(), nullable=True),
    sa.Column('source', sa.String(length=20), nullable=False),
    sa.Column('description', sa.String(length=300), nullable=False),
    sa.Column('amount_cents', sa.Integer(), nullable=False),
    sa.Column('received_on', sa.Date(), nullable=False),
    sa.Column('deposited_to', sa.String(length=10), nullable=False),
    sa.Column('recorded_by', sa.Integer(), nullable=False),
    sa.Column('created_at', app.models.UTCDateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['event_id'], ['event_tags.id'], ),
    sa.ForeignKeyConstraint(['org_id'], ['organizations.id'], ),
    sa.ForeignKeyConstraint(['recorded_by'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.add_column(sa.Column('kind', sa.String(length=20), server_default='reimbursement', nullable=False))
        batch_op.add_column(sa.Column('event_id', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('event_other', sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column('funding_source', sa.String(length=10), server_default='club', nullable=False))
        batch_op.add_column(sa.Column('payee_name', sa.String(length=200), nullable=True))
        batch_op.add_column(sa.Column('due_date', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('paid_at', sa.Date(), nullable=True))
        batch_op.add_column(sa.Column('paid_by', sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column('paid_from', sa.String(length=10), nullable=True))
        batch_op.add_column(sa.Column('payment_ref', sa.String(length=200), nullable=True))
        batch_op.alter_column('line_item_id',
               existing_type=sa.INTEGER(),
               nullable=True)
        batch_op.create_foreign_key('fk_expenses_paid_by_users', 'users', ['paid_by'], ['id'])
        batch_op.create_foreign_key('fk_expenses_event_id_event_tags', 'event_tags', ['event_id'], ['id'])

    with op.batch_alter_table('funding_requests', schema=None) as batch_op:
        batch_op.add_column(sa.Column('event_id', sa.Integer(), nullable=True))
        batch_op.create_foreign_key('fk_funding_requests_event_id_event_tags', 'event_tags', ['event_id'], ['id'])

    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.add_column(sa.Column('require_adviser_signoff', sa.Boolean(), server_default=sa.true(), nullable=False))



def downgrade() -> None:
    with op.batch_alter_table('organizations', schema=None) as batch_op:
        batch_op.drop_column('require_adviser_signoff')

    with op.batch_alter_table('funding_requests', schema=None) as batch_op:
        batch_op.drop_constraint('fk_funding_requests_event_id_event_tags', type_='foreignkey')
        batch_op.drop_column('event_id')

    with op.batch_alter_table('expenses', schema=None) as batch_op:
        batch_op.drop_constraint('fk_expenses_event_id_event_tags', type_='foreignkey')
        batch_op.drop_constraint('fk_expenses_paid_by_users', type_='foreignkey')
        batch_op.alter_column('line_item_id',
               existing_type=sa.INTEGER(),
               nullable=False)
        batch_op.drop_column('payment_ref')
        batch_op.drop_column('paid_from')
        batch_op.drop_column('paid_by')
        batch_op.drop_column('paid_at')
        batch_op.drop_column('due_date')
        batch_op.drop_column('payee_name')
        batch_op.drop_column('funding_source')
        batch_op.drop_column('event_other')
        batch_op.drop_column('event_id')
        batch_op.drop_column('kind')

    op.drop_table('revenue')
    op.drop_table('event_tags')
