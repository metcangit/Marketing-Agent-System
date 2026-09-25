from sqlalchemy import select

from app.db import control_session
from app.models.saas_user import SaasUser
from app.tenancy import migrate_tenant


def main() -> None:
    db = control_session()
    try:
        schemas = list(
            db.execute(
                select(SaasUser.tenant_schema)
                .where(SaasUser.tenant_schema.is_not(None))
                .order_by(SaasUser.id)
            ).scalars()
        )
    finally:
        db.close()

    for schema in schemas:
        if schema:
            print(f"Migrating {schema}")
            migrate_tenant(schema)
    print(f"Tenant migrations complete: {len(schemas)} schema(s)")


if __name__ == "__main__":
    main()
