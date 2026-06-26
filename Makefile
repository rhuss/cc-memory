.PHONY: validate install uninstall reinstall check-hook help

MARKETPLACE := memory-plugin-development
PLUGIN := memory@$(MARKETPLACE)

validate:
	claude plugin validate ./
	claude plugin validate ./memory/

install:
	@CLAUDE_CODE_SIMPLE=1 claude plugin rm $(PLUGIN) 2>/dev/null || true
	@CLAUDE_CODE_SIMPLE=1 claude plugin marketplace rm $(MARKETPLACE) 2>/dev/null || true
	@CLAUDE_CODE_SIMPLE=1 claude plugin marketplace add ./ && echo "Marketplace added."
	CLAUDE_CODE_SIMPLE=1 claude plugin install $(PLUGIN)
	@bash scripts/ensure-hook.sh

uninstall:
	@echo "Removing plugin..."
	@CLAUDE_CODE_SIMPLE=1 claude plugin rm $(PLUGIN) 2>/dev/null || echo "Plugin not installed"
	@echo "Removing marketplace..."
	@CLAUDE_CODE_SIMPLE=1 claude plugin marketplace rm $(MARKETPLACE) 2>/dev/null || echo "Marketplace not installed"
	@echo ""
	@echo "NOTE: SessionEnd hook entry was NOT removed from ~/.claude/settings.json."
	@echo "Remove manually if desired."

reinstall: uninstall install

check-hook:
	@bash scripts/check-hook.sh

help:
	@echo "Available targets:"
	@echo "  validate        - Validate plugin manifests"
	@echo "  install         - Install or update plugin (idempotent)"
	@echo "  uninstall       - Remove plugin and marketplace"
	@echo "  reinstall       - Full reinstall (uninstall + install)"
	@echo "  check-hook      - Verify SessionEnd sync hook is registered"
