.PHONY: migrate create-admin

migrate:
	docker compose up -d --wait postgres
	cd marketing-agent-backend && .venv/bin/alembic upgrade head
	cd marketing-agent-backend && .venv/bin/python -m scripts.migrate_tenants

create-admin:
	@test -n "$(EMAIL)" || (echo "EMAIL is required" && exit 1)
	@test -n "$(NAME)" || (echo "NAME is required" && exit 1)
	cd marketing-agent-backend && .venv/bin/python -m scripts.create_admin --email "$(EMAIL)" --name "$(NAME)"
