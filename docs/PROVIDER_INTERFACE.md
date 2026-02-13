# Research Provider Interface

## Contract
Every research provider must implement this interface:

```python
class ResearchProvider(ABC):
    async def research(self, topic: str, depth: str, max_sections: int) -> ResearchSnapshot
    async def research_stream(self, topic: str, depth: str) -> AsyncIterator[ResearchChunk]
    def provider_name(self) -> str
    def is_available(self) -> bool
```

## Available Providers
| Provider | Status     | Model Default     |
|----------|-----------|-------------------|
| OpenAI   | ✅ Active  | gpt-4o           |
| Claude   | 🔮 Planned | claude-sonnet-4-20250514  |
| Gemini   | 🔮 Planned | gemini-2.0-flash |

## Adding a New Provider
1. Create `packages/research/providers/<name>_provider.py`
2. Implement `ResearchProvider` interface
3. Register in `ProviderRegistry`
4. Add API key storage to `SecretsManager`
5. Add provider-specific prompt templates
6. Write tests with mock responses
