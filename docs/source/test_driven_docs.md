# Test-Driven Documentation

Цей розділ використовує тести як живі приклади використання компонентів.
Тести мають читабельні імена та демонструють коректні і помилкові сценарії.

## Як запускати
- `pytest` — запускає всі приклади з `tests/`.
- `pytest tests/docs/test_user_schema_examples.py -q` — запуск конкретного прикладу.

## Приклади використання схем користувача

```{literalinclude} ../../tests/docs/test_user_schema_examples.py
:language: python
```

## Приклади хешування паролів

```{literalinclude} ../../tests/docs/test_password_hash_examples.py
:language: python
```
