# crm-llm (module 05 lab)

Call an LLM from code: Claude or a local model behind the same client. See the [module README](../README.md).

```bash
make setup      # then put your key in .env (or switch to Ollama)
make hello
make summary ID=C0754
make check      # no key needed: tests use a fake LLM
```
