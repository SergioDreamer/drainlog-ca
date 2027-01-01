# Contributing

Bug reports, questions and small pull requests are welcome. You don't need to write code: telling us
how you use the PHAC files, or which changes matter to you, helps decide what to build next.

## Good places to help

- Describe a real case where a changed or missing past value affected your work.
- Point out a number or a sentence in the report that is unclear or wrong.
- Pick something from the [roadmap](docs/roadmap.md). Open an issue first, so we can agree on the
  approach before you spend time on it.

## Set up and check

You need Docker and `make`. Tests and lint run inside the image, so you don't need Python locally. CI
also runs the Airflow tests and builds the image.

```sh
make lint test          # the main checks; starts a local PostgreSQL
make airflow-test       # only if you changed airflow/
make lock               # only if you changed dependencies in pyproject.toml; needs uv
make down               # stop the database
```

All tests use made-up data. `make test-integration` also checks historical PHAC captures. It needs
files that are not in this repository, so you can skip it.

Where things are: see the layout in
[.github/copilot-instructions.md](.github/copilot-instructions.md#layout).

## Rules

- **Never commit PHAC files** or copies of them. The reasons and the limits on what may be published
  are in [DATA_LICENSE.md](DATA_LICENSE.md).
- **Say "observed change", not "correction",** unless PHAC has confirmed the cause.
- **Don't change an expected number to make a test pass.** If a count moves, explain why in the pull
  request.
- **Keep reports reproducible.** The same database and date must give identical bytes.
- **Comparison rules live in [docs/design.md](docs/design.md#comparison-rules).** If you change one,
  update that section, the tests and the changelog together.
- Use short [conventional commit](https://www.conventionalcommits.org/) messages, such as
  `fix: handle a blank site`.

By contributing, you agree that your code is licensed under the [Apache License 2.0](LICENSE).
