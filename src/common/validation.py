import math


MAX_NAME_LENGTH = 100
MAX_CATEGORY_LENGTH = 50
MAX_PRICE = 1_000_000
MAX_QUANTITY = 100_000


def validate_product(data, partial=False):
    """Return a list of error messages. An empty list means the data is valid.

    partial=True is for updates, where fields are optional but must be valid if sent.
    """
    errors = []

    if not isinstance(data, dict):
        return ["Request body must be a JSON object"]

    def present(field):
        return field in data

    # name
    if present("name"):
        name = data["name"]
        if not isinstance(name, str) or not name.strip():
            errors.append("name must be a non-empty string")
        elif len(name) > MAX_NAME_LENGTH:
            errors.append(f"name must be at most {MAX_NAME_LENGTH} characters")
    elif not partial:
        errors.append("name is required")

    # category
    if present("category"):
        category = data["category"]
        if not isinstance(category, str) or not category.strip():
            errors.append("category must be a non-empty string")
        elif len(category) > MAX_CATEGORY_LENGTH:
            errors.append(f"category must be at most {MAX_CATEGORY_LENGTH} characters")
    elif not partial:
        errors.append("category is required")

    # price (bool is a subclass of int in Python, so reject it explicitly)
    if present("price"):
        price = data["price"]
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            errors.append("price must be a number")
        elif isinstance(price, float) and not math.isfinite(price):
            errors.append("price must be a finite number")
        elif price <= 0:
            errors.append("price must be greater than 0")
        elif price > MAX_PRICE:
            errors.append(f"price must be at most {MAX_PRICE}")
    elif not partial:
        errors.append("price is required")

    # quantity
    if present("quantity"):
        quantity = data["quantity"]
        if isinstance(quantity, bool) or not isinstance(quantity, int):
            errors.append("quantity must be a whole number")
        elif quantity < 0:
            errors.append("quantity must not be negative")
        elif quantity > MAX_QUANTITY:
            errors.append(f"quantity must be at most {MAX_QUANTITY}")
    elif not partial:
        errors.append("quantity is required")

    # unknown fields are rejected, so nobody can sneak extra data into the table
    allowed = {"name", "category", "price", "quantity"}
    for key in data:
        if key not in allowed:
            errors.append(f"unknown field: {key}")

    return errors
