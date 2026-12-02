# crm-data (module 03 lab)

Bronze → silver → gold for the CRM Copilot data. See the [module README](../README.md).

```bash
make setup && make data   # writes output/{bronze,silver,quarantine,gold}/ and output/quality_report.md
make sql                  # an example query over gold
make check
```
