# CLAUDE.md — Project Standards for Code Generation

This file enforces team conventions automatically across all code generation tasks. The assistant will apply these standards without being reminded, across all Python code requests.

## Convention 1: Python Naming Standards

**Rule**: All Python identifiers must follow these standards:
- **Functions & variables**: `snake_case` (never camelCase)
- **Classes**: `PascalCase`
- **Constants**: `UPPER_SNAKE_CASE`
- **Private members**: Leading underscore `_private_method()`
- **Boolean functions**: Start with `is_`, `has_`, `can_`, `should_`

**Examples**:
```python
# ✅ CORRECT
def get_user_by_email(email: str) -> User:
    return db.query(User).filter(User.email == email).first()

class UserService:
    def __init__(self):
        self._db_connection = None
    
    IS_PRODUCTION = True
    
    def is_valid_email(self, email: str) -> bool:
        return "@" in email

# ❌ WRONG
def getUserByEmail(email):  # camelCase
    pass

class user_service:  # lowercase class
    pass

is_prod = True  # Should be IS_PRODUCTION
```

**Enforcement**: Assistant applies this to all generated Python code without being asked.

---

## Convention 2: Error Handling

**Rule**: All functions must include explicit error handling:
- **Define custom exceptions** for domain-specific errors
- **Never use bare `except:`** — always specify exception type
- **Log the error** before re-raising or handling
- **Return meaningful error messages** (never swallow exceptions silently)
- **Validate inputs at function entry** before processing

**Examples**:
```python
# ✅ CORRECT
class UserNotFoundError(Exception):
    """Raised when a user cannot be found in the database."""
    pass

def get_user(user_id: int) -> User:
    """Retrieve user by ID.
    
    Raises:
        ValueError: If user_id is invalid.
        UserNotFoundError: If user does not exist.
    """
    if not isinstance(user_id, int) or user_id <= 0:
        raise ValueError(f"Invalid user_id: {user_id}. Must be positive integer.")
    
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise UserNotFoundError(f"User with id={user_id} not found")
        return user
    except DatabaseError as e:
        logger.error(f"Database error retrieving user {user_id}: {e}")
        raise  # Re-raise for caller to handle

# ❌ WRONG
def get_user(user_id):
    try:
        return db.query(User).filter(User.id == user_id).first()
    except:  # Bare except!
        return None  # Silently fails

def get_user(user_id):
    return db.query(User).filter(User.id == user_id).first()  # No error handling
```

**Enforcement**: Every function generated includes input validation and try/except blocks.

---

## Convention 3: Logging

**Rule**: All code must include appropriate logging:
- **Import logging**: `import logging` and `logger = logging.getLogger(__name__)`
- **Log levels**:
  - `DEBUG`: Detailed info for debugging (variable values, intermediate states)
  - `INFO`: General informational messages (function entry/exit for key paths)
  - `WARNING`: Something unexpected happened but code continues (retries, fallbacks)
  - `ERROR`: Error occurred, operation failed, exception caught
- **Never use `print()`** — always use logger
- **Log before raising exceptions** (logger.error, then raise)
- **Include context**: Who (user_id), What (action), Why (reason if relevant)

**Examples**:
```python
# ✅ CORRECT
import logging

logger = logging.getLogger(__name__)

class UserService:
    def create_user(self, email: str, name: str) -> User:
        """Create a new user."""
        logger.info(f"Creating user: email={email}")
        
        if not self._is_valid_email(email):
            logger.warning(f"Invalid email format: {email}")
            raise ValueError(f"Invalid email: {email}")
        
        try:
            user = User(email=email, name=name)
            db.session.add(user)
            db.session.commit()
            logger.info(f"User created successfully: id={user.id}, email={email}")
            return user
        except DatabaseError as e:
            logger.error(f"Failed to create user {email}: {e}")
            raise

    def delete_user(self, user_id: int) -> None:
        """Delete a user by ID."""
        logger.debug(f"Attempting to delete user_id={user_id}")
        
        try:
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                logger.warning(f"User not found for deletion: id={user_id}")
                return
            
            db.session.delete(user)
            db.session.commit()
            logger.info(f"User deleted: id={user_id}")
        except DatabaseError as e:
            logger.error(f"Failed to delete user {user_id}: {e}")
            raise

# ❌ WRONG
def create_user(email, name):
    print(f"Creating {email}")  # print() instead of logger
    user = User(email=email, name=name)
    db.session.add(user)
    db.session.commit()  # No error handling, no logging
    return user

def create_user(email, name):
    logger.info(f"User created")  # No context (no email/id)
    return User(email=email, name=name)
```

**Enforcement**: Every generated function includes logger setup and appropriate log statements.

---

## Verification

These 3 conventions will be verified across **2 unrelated code-generation requests**:
1. Request 1: User authentication module
2. Request 2: Order processing service

Both will be checked for:
- ✅ All identifiers follow snake_case/PascalCase/UPPER_SNAKE_CASE rules
- ✅ All functions include input validation and try/except blocks
- ✅ All functions include logger.info/warning/error statements

**Success**: Both modules pass all 3 convention checks without requiring reminders.
