# Solutions — module 01

Try first. Peek only after you have a failing test and a real attempt.

<details>
<summary>risk_band()</summary>

```python
def risk_band(score: int) -> str:
    if not 0 <= score <= 100:
        raise ValueError(f"score must be 0-100, got {score}")
    if score < 40:
        return "high"
    if score < 70:
        return "medium"
    return "low"
```

Then add a `Risk` column to `cmd_health` in `cli.py`, and a test for it.
</details>
