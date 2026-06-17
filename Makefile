.PHONY: validate install uninstall reinstall check-hook help

MARKETPLACE := memory-plugin-development
PLUGIN := memory@$(MARKETPLACE)

validate:
	claude plugin validate ./
	claude plugin validate ./memory/

install:
	@claude plugin rm $(PLUGIN) 2>/dev/null || true
	@claude plugin marketplace rm $(MARKETPLACE) 2>/dev/null || true
	@claude plugin marketplace add ./ && echo "Marketplace added."
	claude plugin install $(PLUGIN)
	@bash scripts/ensure-hook.sh
	@echo ""
	@echo "=== POST-INSTALL ==="
	@echo "Remove these sections from ~/.claude/CLAUDE.md (now provided by plugin):"
	@echo "  - Memory Lifecycle Awareness"
	@echo "  - Cross-Project Insights"
	@echo "  - Entity Resolution for Memories"

uninstall:
	@echo "Removing plugin..."
	@claude plugin rm $(PLUGIN) 2>/dev/null || echo "Plugin not installed"
	@echo "Removing marketplace..."
	@claude plugin marketplace rm $(MARKETPLACE) 2>/dev/null || echo "Marketplace not installed"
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
