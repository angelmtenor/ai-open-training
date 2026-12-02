# crm-api (module 10 lab)

The CRM Copilot's domain service: customers, their health score and follow-up tasks, over HTTP. See the [module README](../README.md).

```bash
make setup
make seed          # load the module 03 gold snapshot into output/crm.db
make run           # http://127.0.0.1:8100/docs
make check
make docker-run    # the same service in a container
```
