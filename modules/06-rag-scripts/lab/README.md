# crm-rag (module 06 lab)

Retrieval-augmented generation over the Acme knowledge base and over this course. See the [module README](../README.md).

```bash
make setup && make index && make compare
make ask Q="Can a yearly customer cancel mid-term?"
make index S=course_docs && make ask S=course_docs Q="How do I start module 12?"
```
