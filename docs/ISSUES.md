# Issues

## 1. Improve database integrity error handling in menu operations.

- Handle `sqlite3.IntegrityError` closer to the operation that causes it.
- Allow users to recover from database errors without restarting the application.
- Preserve meaningful error messages.