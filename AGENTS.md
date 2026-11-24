# Development

Member 3 owns the assistant, memory, reminders and controller interface. Keep the core standard-library
only and preserve the documented entry points. Run pytest and Ruff before commits. Preserve user changes
and push without force. Keep weights, credentials, recordings and databases outside Git. Follow
[architecture and safety](docs/ARCHITECTURE.md) and update [test evidence](docs/TESTING.md).

Read [PROJECT_STATUS.md](PROJECT_STATUS.md) first. Use the latest validated branch until it is consolidated into main. Keep status concise and update in place; do not append duplicate development briefs. Distinguish mock, host and target-hardware evidence. Local LLM is optional, not a deployment requirement.
