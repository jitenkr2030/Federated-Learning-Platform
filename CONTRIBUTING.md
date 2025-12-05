# Contributing to Federated Learning Platform

Thank you for your interest in contributing to the Federated Learning Platform! This document provides guidelines and instructions for contributing.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Submitting Changes](#submitting-changes)
- [Code Style](#code-style)
- [Documentation](#documentation)

## Code of Conduct

This project adheres to a Code of Conduct. By participating, you are expected to uphold this code. Please report unacceptable behavior to the maintainers.

## Getting Started

1. **Fork the repository** on GitHub
2. **Clone your fork** locally:
   ```bash
   git clone https://github.com/YOUR-USERNAME/federated-learning-platform.git
   cd federated-learning-platform
   ```
3. **Add the upstream remote**:
   ```bash
   git remote add upstream https://github.com/example/federated-learning-platform.git
   ```

## Development Setup

### Prerequisites

- Python 3.10+
- Docker and Docker Compose
- Git

### Setup

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install development dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install

# Start dependencies
docker-compose -f infra/docker/docker-compose.yml up -d postgres redis

# Run migrations
cd services/coordinator && alembic upgrade head && cd ../..

# Verify setup
make test
```

## Making Changes

### Branch Naming

Use descriptive branch names:

- `feature/add-async-aggregation`
- `fix/client-heartbeat-timeout`
- `docs/update-api-reference`
- `refactor/improve-db-queries`

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Formatting
- `refactor`: Code refactoring
- `test`: Adding tests
- `chore`: Maintenance

Examples:
```
feat(aggregator): add support for FedProx algorithm

fix(coordinator): handle client timeout correctly

docs(api): update authentication examples
```

## Testing

### Running Tests

```bash
# Run all tests
make test

# Run unit tests only
make test-unit

# Run integration tests
make test-integration

# Run with coverage
make coverage
```

### Writing Tests

- Place unit tests in `tests/unit/`
- Place integration tests in `tests/integration/`
- Place e2e tests in `tests/e2e/`
- Use descriptive test names
- Follow AAA pattern (Arrange, Act, Assert)

Example:
```python
@pytest.mark.unit
class TestSecureAggregation:
    def test_aggregate_updates_with_valid_inputs(self):
        # Arrange
        updates = [np.array([1, 2, 3]), np.array([4, 5, 6])]

        # Act
        result = aggregate(updates)

        # Assert
        expected = np.array([2.5, 3.5, 4.5])
        np.testing.assert_array_equal(result, expected)
```

## Submitting Changes

### Pull Request Process

1. **Update your fork**:
   ```bash
   git fetch upstream
   git rebase upstream/main
   ```

2. **Create a feature branch**:
   ```bash
   git checkout -b feature/your-feature
   ```

3. **Make your changes** and commit

4. **Push to your fork**:
   ```bash
   git push origin feature/your-feature
   ```

5. **Open a Pull Request** on GitHub

### PR Checklist

- [ ] Code follows style guidelines
- [ ] Tests pass locally
- [ ] New tests added for new features
- [ ] Documentation updated if needed
- [ ] Commit messages follow conventions
- [ ] PR description explains the changes

### Review Process

1. Automated checks run (lint, test, build)
2. Maintainers review the code
3. Address feedback and update PR
4. Once approved, maintainers merge

## Code Style

### Python

We use:
- **Black** for formatting
- **isort** for import sorting
- **Ruff** for linting
- **mypy** for type checking

Run formatters:
```bash
make format
```

Run linters:
```bash
make lint
```

### Key Guidelines

- Use type hints for all functions
- Write docstrings for public functions
- Keep functions focused and small
- Prefer composition over inheritance
- Handle errors explicitly

Example:
```python
from typing import Optional

def calculate_privacy_budget(
    epsilon: float,
    delta: float,
    num_rounds: int,
) -> dict[str, float]:
    """
    Calculate cumulative privacy budget.

    Args:
        epsilon: Privacy parameter epsilon per round.
        delta: Privacy parameter delta per round.
        num_rounds: Number of training rounds.

    Returns:
        Dictionary with cumulative epsilon and delta.

    Raises:
        ValueError: If epsilon or delta are not positive.
    """
    if epsilon <= 0 or delta <= 0:
        raise ValueError("Epsilon and delta must be positive")

    cumulative_epsilon = epsilon * num_rounds
    cumulative_delta = delta * num_rounds

    return {
        "cumulative_epsilon": cumulative_epsilon,
        "cumulative_delta": cumulative_delta,
    }
```

## Documentation

### API Documentation

- API docs are auto-generated from docstrings
- Update docstrings when changing endpoints
- Include request/response examples

### Markdown Documentation

- Place in `docs/` directory
- Use clear headings and structure
- Include code examples
- Update table of contents

### Changelog

- Update `CHANGELOG.md` for user-facing changes
- Follow Keep a Changelog format
- Include migration notes for breaking changes

## Getting Help

- **Issues**: Open a GitHub issue for bugs or features
- **Discussions**: Use GitHub Discussions for questions
- **Security**: Report security issues privately to maintainers

## Recognition

Contributors are recognized in:
- Release notes
- Contributors file
- Project documentation

Thank you for contributing!
