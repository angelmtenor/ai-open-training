# Contributing

Thanks for helping improve AI Open Training.

## Ways to help

- **Found a mistake or a broken command?** Open an issue with the module number, the step, your
  platform (WSL, Ubuntu, macOS, VM) and the exact output.
- **Want to improve a module?** Open a pull request. Keep it to one module or one concern.
- **Teaching with it?** Tell us what worked and what didn't in an issue. That feedback shapes the
  next version.

## Development

```bash
make setup      # install the repo's dev tools with uv
make site       # regenerate docs/ and the README table after editing curriculum.yaml or a module README
make check      # lint, every lab's tests, and a check that docs/ is up to date
```

Read [AGENTS.md](AGENTS.md) for the writing style and the structure every module follows. The same
rules apply to humans and coding agents.

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org/): `feat(module-05): add streaming
example`, `fix(site): broken link in module 12`, `docs: clarify WSL memory limits`.

## Code of conduct

Be kind and assume good intent. Beginners are the main audience of this course, so questions are
always welcome.
