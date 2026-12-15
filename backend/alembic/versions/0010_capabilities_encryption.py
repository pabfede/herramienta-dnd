"""Phase 10: Dynamic Capabilities & Advanced Permission System.

Revision ID: 0010
Revises: 0009
Create Date: 2026-12-15 20:00:00.000000

"""
from collections.abc import Sequence
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # role_capability: Maps roles to granular capabilities
    op.create_table(
        'role_capability',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('campaign_id', sa.String(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('entity_type', sa.String(), nullable=False),
        sa.Column('capability', sa.String(), nullable=False),
        sa.Column('inherits_from', sa.String(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('campaign_id', 'role', 'entity_type', 'capability', name='uq_role_capability'),
    )
    op.create_index('ix_role_capability_campaign', 'role_capability', ['campaign_id'])
    op.create_index('ix_role_capability_role', 'role_capability', ['role'])
    op.create_index('ix_role_capability_entity', 'role_capability', ['entity_type'])

    # capability_definition: Reference definitions of available capabilities
    op.create_table(
        'capability_definition',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('entity_type', sa.String(), nullable=False, unique=True),
        sa.Column('capabilities', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )

    # delegated_access: User A grants User B permission to approve on behalf of A
    op.create_table(
        'delegated_access',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('campaign_id', sa.String(), nullable=False),
        sa.Column('delegator_id', sa.String(), nullable=False),
        sa.Column('delegate_id', sa.String(), nullable=False),
        sa.Column('entity_type', sa.String(), nullable=True),
        sa.Column('capability', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint(
            'campaign_id', 'delegator_id', 'delegate_id', 'capability', 'entity_type',
            name='uq_delegated_access'
        ),
    )
    op.create_index('ix_delegated_access_campaign', 'delegated_access', ['campaign_id'])
    op.create_index('ix_delegated_access_delegator', 'delegated_access', ['delegator_id'])
    op.create_index('ix_delegated_access_delegate', 'delegated_access', ['delegate_id'])

    # time_limited_access: Grant access that expires after a duration
    op.create_table(
        'time_limited_access',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('campaign_id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=False),
        sa.Column('entity_id', sa.String(), nullable=True),
        sa.Column('entity_type', sa.String(), nullable=False),
        sa.Column('capability', sa.String(), nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(), nullable=False),
        sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_time_limited_access_campaign', 'time_limited_access', ['campaign_id'])
    op.create_index('ix_time_limited_access_user', 'time_limited_access', ['user_id'])
    op.create_index('ix_time_limited_access_expires', 'time_limited_access', ['expires_at'])

    # conditional_access: Grant access based on campaign state conditions
    op.create_table(
        'conditional_access',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('campaign_id', sa.String(), nullable=False),
        sa.Column('role', sa.String(), nullable=False),
        sa.Column('entity_type', sa.String(), nullable=False),
        sa.Column('capability', sa.String(), nullable=False),
        sa.Column('condition_type', sa.String(), nullable=False),
        sa.Column('condition_value', sa.String(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False, default=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('created_by', sa.String(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_conditional_access_campaign', 'conditional_access', ['campaign_id'])
    op.create_index('ix_conditional_access_role', 'conditional_access', ['role'])
    op.create_index('ix_conditional_access_entity', 'conditional_access', ['entity_type'])

    # encrypted_attribute: Track encrypted sensitive fields
    op.create_table(
        'encrypted_attribute',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('campaign_id', sa.String(), nullable=False),
        sa.Column('entity_id', sa.String(), nullable=False),
        sa.Column('entity_type', sa.String(), nullable=False),
        sa.Column('attribute_name', sa.String(), nullable=False),
        sa.Column('encrypted_value', sa.String(), nullable=False),
        sa.Column('iv', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('entity_id', 'attribute_name', name='uq_encrypted_attribute'),
    )
    op.create_index('ix_encrypted_attribute_campaign', 'encrypted_attribute', ['campaign_id'])
    op.create_index('ix_encrypted_attribute_entity', 'encrypted_attribute', ['entity_id', 'entity_type'])


def downgrade() -> None:
    op.drop_index('ix_encrypted_attribute_entity', 'encrypted_attribute')
    op.drop_index('ix_encrypted_attribute_campaign', 'encrypted_attribute')
    op.drop_table('encrypted_attribute')

    op.drop_index('ix_conditional_access_entity', 'conditional_access')
    op.drop_index('ix_conditional_access_role', 'conditional_access')
    op.drop_index('ix_conditional_access_campaign', 'conditional_access')
    op.drop_table('conditional_access')

    op.drop_index('ix_time_limited_access_expires', 'time_limited_access')
    op.drop_index('ix_time_limited_access_user', 'time_limited_access')
    op.drop_index('ix_time_limited_access_campaign', 'time_limited_access')
    op.drop_table('time_limited_access')

    op.drop_index('ix_delegated_access_delegate', 'delegated_access')
    op.drop_index('ix_delegated_access_delegator', 'delegated_access')
    op.drop_index('ix_delegated_access_campaign', 'delegated_access')
    op.drop_table('delegated_access')

    op.drop_table('capability_definition')

    op.drop_index('ix_role_capability_entity', 'role_capability')
    op.drop_index('ix_role_capability_role', 'role_capability')
    op.drop_index('ix_role_capability_campaign', 'role_capability')
    op.drop_table('role_capability')
