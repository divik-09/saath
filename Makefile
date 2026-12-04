.PHONY: db api web test seed build

db:        ## start Postgres and create the test database
	docker compose up -d db
	sleep 3; docker compose exec db createdb -U saath saath_test 2>/dev/null || true

api:       ## run the API on :8000 (applies migrations first)
	cd backend && alembic upgrade head && DEV_LOGIN=true uvicorn app.main:app --reload --port 8000

web:       ## run the frontend on :5173
	cd frontend && npm install && npm run dev

test:      ## backend tests (needs `make db`) and frontend type check
	cd backend && python -m pytest
	cd frontend && npm run typecheck

seed:      ## made-up riders for local development only
	cd backend && python -m scripts.seed_demo

build:     ## production image
	docker build -t saath .
