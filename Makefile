.PHONY: doctor setup dev smoke test e2e down live live-down cli auth web-check
doctor:
	./scripts/check-env.sh
setup:
	./scripts/bootstrap.sh
dev:
	./scripts/dev-up.sh
smoke:
	./scripts/smoke-test.sh
test:
	./scripts/test.sh
	$(MAKE) web-check
web-check:
	cd frontend && npm run typecheck && npm run lint && npm run build
e2e:
	bash -c 'source scripts/common.sh; cd frontend && node fixture.mjs && npm test'
live:
	LIVE=1 ./scripts/dev-up.sh
cli:
	./scripts/install-cli.sh
auth:
	./scripts/authorize.sh
live-down:
	LIVE=1 ./scripts/dev-down.sh
down:
	./scripts/dev-down.sh

.PHONY: stack
stack:
	bash scripts/stack.sh up

.PHONY: install test-install
install:
	@python3 scripts/install.py
test-install:
	python3 -m unittest discover -s scripts -p 'test_install*.py'
