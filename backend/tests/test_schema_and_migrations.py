"""Tests verifying SQL migration integrity, 1:1 SQLAlchemy model parity, and Tamil Nadu seed safety."""

from __future__ import annotations

import re
from pathlib import Path

from app.models import Base

REPO_ROOT = Path(__file__).resolve().parents[2]
MIGRATIONS_DIR = REPO_ROOT / "supabase" / "migrations"
SEED_FILE = REPO_ROOT / "supabase" / "seed" / "001_tamil_nadu_launch.sql"

EXPECTED_PUBLIC_TABLES = {
    "states",
    "districts",
    "pincodes",
    "warehouse_serviceability",
    "user_profiles",
    "user_roles",
    "warehouse_staff_assignments",
    "user_addresses",
    "sellers",
    "seller_documents",
    "seller_status_history",
    "categories",
    "catalog_products",
    "product_reviews",
    "product_variants",
    "seller_listings",
    "commission_rules",
    "warehouses",
    "warehouse_zones",
    "warehouse_bins",
    "inbound_shipments",
    "inbound_shipment_items",
    "inventory_lots",
    "inventory_balances",
    "inventory_movements",
    "stock_reservations",
    "carts",
    "cart_items",
    "orders",
    "order_items",
    "order_status_history",
    "pick_tasks",
    "pick_task_items",
    "shipments",
    "shipment_items",
    "shipment_tracking_events",
    "payments",
    "payment_webhook_events",
    "return_requests",
    "return_items",
    "refunds",
    "seller_ledger_entries",
    "seller_payouts",
    "seller_payout_items",
    "suppliers",
    "raw_materials",
    "raw_material_purchases",
    "raw_material_movements",
    "bom_items",
    "production_orders",
    "production_material_consumptions",
    "sales_history_daily",
    "ai_model_artifacts",
    "demand_forecasts",
    "inventory_predictions",
    "ai_catalog_generations",
}


def _load_all_migrations_sql() -> tuple[list[Path], str]:
    files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9][0-9]_*.sql"))
    combined = "\n".join(f.read_text(encoding="utf-8") for f in files)
    return files, combined


def test_migration_sequence_is_complete_and_non_destructive() -> None:
    files, combined_sql = _load_all_migrations_sql()
    assert len(files) == 11
    prefixes = [f.name[:4] for f in files]
    assert prefixes == [f"{i:04d}" for i in range(1, 12)]

    lowered = combined_sql.lower()
    assert "drop table" not in lowered
    assert "drop schema" not in lowered
    assert "truncate " not in lowered


def test_security_remediation_migration_0011() -> None:
    sql_0010 = (MIGRATIONS_DIR / "0010_rls_and_storage_policies.sql").read_text(encoding="utf-8")
    sql_0011 = (MIGRATIONS_DIR / "0011_security_remediation.sql").read_text(encoding="utf-8")
    sql_statements = "\n".join(
        line for line in sql_0011.splitlines() if not line.lstrip().startswith("--")
    )
    upper_sql = sql_statements.upper()

    # Transaction safety: compatible with Supabase CLI runner (no inner BEGIN/COMMIT
    # matching 0001-0010) and contains only transactional PostgreSQL DDL.
    assert not re.search(r"^\s*(BEGIN|COMMIT)\s*;", sql_statements, flags=re.IGNORECASE | re.MULTILINE)
    for forbidden_non_tx in ("CONCURRENTLY", "VACUUM", "ALTER SYSTEM", "DISCARD"):
        assert forbidden_non_tx not in upper_sql

    # Legacy policy cleanup and idempotent replacement policy cleanup
    assert 'DROP POLICY IF EXISTS "user_profiles_self_update" ON public.user_profiles;' in sql_statements
    expected_policy_replacements = [
        ("public.user_addresses", "user_addresses_self_all", "user_addresses_self_select"),
        ("public.carts", "carts_self_all", "carts_self_select"),
        ("public.cart_items", "cart_items_self_all", "cart_items_self_select"),
        ("public.warehouses", "warehouses_auth_select", "warehouses_scoped_select"),
    ]
    for table_name, old_policy, new_policy in expected_policy_replacements:
        drop_old = f'DROP POLICY IF EXISTS "{old_policy}" ON {table_name};'
        drop_new = f'DROP POLICY IF EXISTS "{new_policy}" ON {table_name};'
        create_new = f'CREATE POLICY "{new_policy}" ON {table_name}'
        assert drop_old in sql_statements
        assert drop_new in sql_statements
        assert create_new in sql_statements
        assert sql_statements.index(drop_old) < sql_statements.index(create_new)
        assert sql_statements.index(drop_new) < sql_statements.index(create_new)

    # Every CREATE POLICY in 0011 must drop itself first for reapplication safety
    created_policies = re.findall(r'CREATE POLICY "([^"]+)" ON ([a-z_.]+)', sql_statements)
    assert len(created_policies) == 4
    for pol_name, tbl_name in created_policies:
        assert f'DROP POLICY IF EXISTS "{pol_name}" ON {tbl_name};' in sql_statements

    # Warehouses policy restricts direct access strictly to admin and assigned staff (no sellers/blanket active)
    wh_policy_match = re.search(
        r'CREATE POLICY "warehouses_scoped_select" ON public\.warehouses(.*?);',
        sql_statements,
        flags=re.DOTALL,
    )
    assert wh_policy_match is not None
    wh_body = wh_policy_match.group(1)
    assert "public.current_user_has_role('admin')" in wh_body
    assert "public.current_user_assigned_to_warehouse(id)" in wh_body
    assert "sellers" not in wh_body.lower()
    assert "onboarding_status" not in wh_body.lower()
    assert "is_active" not in wh_body.lower()

    # Preserve exact helper function signatures/attributes from 0010 and add active-profile enforcement
    expected_helpers = [
        r"CREATE OR REPLACE FUNCTION public\.current_user_has_role\(target_role TEXT\)\s+RETURNS BOOLEAN\s+LANGUAGE sql\s+STABLE\s+SECURITY DEFINER\s+SET search_path = public",
        r"CREATE OR REPLACE FUNCTION public\.current_user_seller_id\(\)\s+RETURNS UUID\s+LANGUAGE sql\s+STABLE\s+SECURITY DEFINER\s+SET search_path = public",
        r"CREATE OR REPLACE FUNCTION public\.current_user_assigned_to_warehouse\(target_warehouse_id UUID\)\s+RETURNS BOOLEAN\s+LANGUAGE sql\s+STABLE\s+SECURITY DEFINER\s+SET search_path = public",
    ]
    for sig_pattern in expected_helpers:
        assert re.search(sig_pattern, sql_0010) is not None
        assert re.search(sig_pattern, sql_statements) is not None

    assert sql_statements.count("up.is_active = TRUE") == 3
    assert "ur.role = 'warehouse_staff'" in sql_statements
    assert sql_statements.count("ur.is_active = TRUE") == 2
    assert sql_statements.count("SECURITY DEFINER") == 3
    assert sql_statements.count("SET search_path = public") == 3
    assert "FORCE ROW LEVEL SECURITY" not in upper_sql
    assert "GRANT " not in upper_sql
    assert "REVOKE " not in upper_sql
    assert "USING (TRUE)" not in upper_sql
    assert "WITH CHECK (TRUE)" not in upper_sql


def test_migrations_and_sqlalchemy_models_cover_all_56_tables() -> None:
    _, combined_sql = _load_all_migrations_sql()

    created_tables = set(
        re.findall(r"CREATE TABLE IF NOT EXISTS public\.([a-z_]+)\s*\(", combined_sql)
    )
    assert created_tables == EXPECTED_PUBLIC_TABLES

    model_tables = {
        table_name
        for table_name in Base.metadata.tables.keys()
        if not table_name.startswith("auth.")
    }
    assert model_tables == EXPECTED_PUBLIC_TABLES


def test_migration_columns_match_sqlalchemy_models() -> None:
    _, combined_sql = _load_all_migrations_sql()

    for table_name in EXPECTED_PUBLIC_TABLES:
        pattern = rf"CREATE TABLE IF NOT EXISTS public\.{table_name}\s*\((.*?)\);"
        match = re.search(pattern, combined_sql, flags=re.DOTALL)
        assert match is not None, f"Missing DDL block for {table_name}"

        ddl_cols: set[str] = set()
        paren_depth = 0
        for raw_line in match.group(1).splitlines():
            line = raw_line.strip()
            if not line or line.startswith("--"):
                continue
            if paren_depth == 0:
                upper = line.upper()
                if not upper.startswith(
                    ("CONSTRAINT ", "FOREIGN KEY", "PRIMARY KEY", "UNIQUE ", "CHECK ", "REFERENCES ")
                ):
                    col_name = line.split()[0]
                    ddl_cols.add(col_name)
            paren_depth += line.count("(") - line.count(")")

        orm_cols = set(Base.metadata.tables[table_name].columns.keys())
        assert ddl_cols == orm_cols, f"Column mismatch on {table_name}: DDL={ddl_cols - orm_cols}, ORM={orm_cols - ddl_cols}"


def test_required_business_constraints_and_rls_present() -> None:
    _, combined_sql = _load_all_migrations_sql()
    rls_sql = (MIGRATIONS_DIR / "0010_rls_and_storage_policies.sql").read_text(encoding="utf-8")

    for required_constraint in [
        "chk_inventory_balances_on_hand",
        "chk_inventory_balances_reserved",
        "fk_inventory_balances_lot_ownership",
        "uq_orders_customer_idempotency",
        "uq_webhook_provider_event",
        "uq_seller_listings_seller_variant",
        "uq_sales_history_daily",
    ]:
        assert required_constraint in combined_sql

    rls_tables = set(
        re.findall(r"ALTER TABLE public\.([a-z_]+)\s+ENABLE ROW LEVEL SECURITY;", rls_sql)
    )
    assert rls_tables == EXPECTED_PUBLIC_TABLES
    assert "('seller-documents', 'seller-documents', FALSE)" in rls_sql
    restricted_section = rls_sql.split("-- Self-Owned")[1]
    assert "USING (TRUE)" not in restricted_section


def test_tamil_nadu_seed_script_is_idempotent_and_clean() -> None:
    assert SEED_FILE.exists()
    seed_sql = SEED_FILE.read_text(encoding="utf-8")

    assert "('TN', 'Tamil Nadu', '33', TRUE)" in seed_sql
    for hub in ("TN-CHN-01", "TN-CBE-01", "TN-MDU-01"):
        assert hub in seed_sql
    assert "ON CONFLICT" in seed_sql

    # Ensure seed script does not insert fake customers, sellers, or orders.
    lowered = seed_sql.lower()
    assert "insert into public.user_profiles" not in lowered
    assert "insert into public.sellers" not in lowered
    assert "insert into public.orders" not in lowered
