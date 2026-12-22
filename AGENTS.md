# Repository Guidelines

## Project Structure

The repository is currently an empty workspace: no application source, tests, assets, or package/build manifests are present. Keep implementation code, tests, and static assets in clearly named directories (for example, `src/`, `tests/`, and `assets/`) as the project takes shape. Put shared contributor documentation at the repository root.

## Build, Test, and Development

No build or development commands are configured yet. When adding a language or framework, document its setup and canonical commands in the project README and keep them reproducible from a clean checkout. Run the relevant build and test commands before submitting changes; do not introduce commands that assume undeclared local tools or files.

## Coding Style and Naming

Follow the formatter and linter adopted by each language or framework, and commit their configuration with the code. Use descriptive, consistent names: `PascalCase` for types where idiomatic, `camelCase` for functions and variables in JavaScript or TypeScript, and `snake_case` for Python modules and functions. Match existing conventions as files are added, and keep functions focused.

## Testing

No test framework or coverage requirement is established. Add tests alongside each new feature or bug fix, name them according to the chosen framework's conventions, and document the test command. Include regression coverage for fixes and keep tests independent of developer-specific machine state.

## Commits and Pull Requests

There is no Git history available to establish a commit message convention. Use concise imperative commit subjects (for example, `Add inventory import`) until the project adopts a standard. Pull requests should explain the change and its motivation, link related issues when applicable, list verification performed, and include screenshots for user-facing changes.

## Configuration and Secrets

Keep credentials and machine-specific configuration out of version control. Provide safe examples and document required environment variables when the application configuration is introduced.
