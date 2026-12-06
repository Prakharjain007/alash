"""Live, allowlisted search documents and a model-versioned pgvector cache."""

from alembic import op

revision = "ab91ec7526d0"
down_revision = "7b1c2d3e4f50"
branch_labels = None
depends_on = None

DOCUMENTS = """
CREATE VIEW search_documents AS
SELECT studio_id, id, 'clients'::text AS kind, full_name::text AS title,
       concat_ws(' ', 'Client', full_name, city, company) AS body,
       '/clients/' || id AS href, NULL::uuid AS order_id FROM clients
UNION ALL
SELECT studio_id, id, 'bookings', title,
       concat_ws(' ', 'Booking', title, number, status, package_name, deliver_by),
       '/bookings/' || id, id FROM orders
UNION ALL
SELECT f.studio_id, f.id, 'bookings', o.title || ' - ' || f.name,
       concat_ws(' ', 'Event', o.title, o.number, f.name, f.event_date, f.start_time, f.end_time, f.venue),
       '/bookings/' || o.id, o.id
FROM event_functions f JOIN orders o ON o.id = f.order_id AND o.studio_id = f.studio_id
UNION ALL
SELECT studio_id, id, 'tasks', title,
       concat_ws(' ', 'Task', title, CASE WHEN done_at IS NULL THEN 'open' ELSE 'done' END, priority, due_at),
       '/tasks', NULL FROM tasks
UNION ALL
SELECT studio_id, id, 'leads', name, concat_ws(' ', 'Lead enquiry', name, service, status, event_date),
       '/leads', NULL FROM leads
UNION ALL
SELECT studio_id, id, 'invoices', number,
       concat_ws(' ', 'Invoice', number, status, issue_date, due_date, 'total INR', total_paise / 100.0),
       '/billing/invoices/' || id, order_id FROM invoices
UNION ALL
SELECT studio_id, id, 'quotations', title,
       concat_ws(' ', 'Quotation', title, number, 'amount INR', amount_paise / 100.0),
       CASE WHEN order_id IS NULL THEN '/billing/quotations'
            ELSE '/bookings/' || order_id || '?tab=quotation' END,
       order_id FROM quotations
UNION ALL
SELECT studio_id, id, 'terms', title,
       concat_ws(' ', 'Quotation terms and conditions', title, left(body, 2400)),
       '/settings/billing#terms-library', NULL FROM terms_snippets
UNION ALL
SELECT studio_id, id, 'galleries', title, concat_ws(' ', 'Gallery album', title, album_id),
       '/bookings/' || order_id || '?tab=gallery', order_id FROM galleries
UNION ALL
SELECT studio_id, studio_id, 'profile', 'Studio page',
       concat_ws(' ', 'Studio page portfolio', slug, headline, service_area, left(about, 1200),
           CASE WHEN published THEN 'published' ELSE 'unpublished' END),
       '/settings/page', NULL FROM studio_profiles
UNION ALL
SELECT studio_id, id, 'crew', name,
       concat_ws(' ', 'Crew member', name, role, CASE WHEN is_active THEN 'active' ELSE 'inactive' END),
       '/crew', NULL FROM crew_members
UNION ALL
SELECT id, id, 'settings', 'Studio settings',
       concat_ws(' ', 'Studio settings', name, city, 'timezone', timezone),
       '/settings/studio', NULL FROM studios
UNION ALL
SELECT studio_id, id, 'drive', 'Google Drive storage',
       concat_ws(' ', 'Google Drive storage quota', status,
           CASE WHEN is_default THEN 'default account' END,
           'bytes used', quota_used, 'byte limit', quota_limit, 'checked at', quota_checked_at),
       '/settings/drive#how', NULL FROM drive_connections
"""


def upgrade() -> None:
    op.execute(DOCUMENTS)
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
                CREATE EXTENSION IF NOT EXISTS vector;
                CREATE TABLE search_vectors (
                    studio_id uuid NOT NULL REFERENCES studios(id) ON DELETE CASCADE,
                    kind text NOT NULL,
                    id uuid NOT NULL,
                    model text NOT NULL,
                    content_hash text NOT NULL,
                    embedding vector(1024) NOT NULL,
                    lexemes tsvector NOT NULL,
                    PRIMARY KEY (studio_id, kind, id, model)
                );
                CREATE INDEX ix_search_vectors_lexemes ON search_vectors USING gin (lexemes);
            END IF;
        END $$;
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS search_vectors")
    op.execute("DROP VIEW search_documents")
