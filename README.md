=========================
Django Caching Utilities
=========================

This package provides utilities for caching in Django applications, allowing you to cache function results easily and efficiently. The key features include customizable cache keys, cache invalidation, and the ability to bypass caching when necessary.

Main Features
=============

- **`cache_this` Decorator**: A powerful decorator to cache the results of any function with customizable cache keys and timeouts.
- **Cache Key Strategies**: Different classes to define how cache keys are generated, including prefixed keys and format-based keys.
- **Advanced Cache Management**: Built-in support for cache invalidation, refreshing, and custom caching behavior.

Installation
============

To use this package, you can install it directly from the GitHub repository using pip:

.. code-block:: bash

    pip install git+https://github.com/forwalk-org/django_cache_this.git

After installation, add `cache_this` to your `INSTALLED_APPS` in your Django settings.

Usage
=====

### Basic Example

Here is a simple example demonstrating how to use the `cache_this` decorator to cache the result of a function:

.. code-block:: python

    from cache_this import cache_this

    @cache_this(timeout=600)
    def expensive_computation(param1, param2):
        # Perform some expensive operations
        return result

    # The first call will compute the result and store it in the cache
    result = expensive_computation(1, 2)

    # Subsequent calls will fetch the result from the cache
    result = expensive_computation(1, 2)

### Using Custom Cache Keys

You can define custom cache keys using the provided key generation classes. For instance, using `PrefixedKey`:

.. code-block:: python

    from cache_this import cache_this, PrefixedKey

    prefixed_cache_key = PrefixedKey(prefix="my_app:")

    @cache_this(cache_key=prefixed_cache_key)
    def my_function(arg1, arg2):
        return arg1 + arg2

    # This will generate cache keys like: "my_app:arg1=1:arg2=2"
    result = my_function(1, 2)

### Using with Classes and Methods

When used on an instance method, the decorator automatically detects the `self` argument and renames it to `instance`. By default, it uses `str(instance)` in the cache key.

.. code-block:: python

    class MyService:
        @cache_this()
        def get_data(self, val):
            # The cache key will include str(self)
            return compute(val)

For more control, you can use `FormatKey` to access specific attributes of the instance:

.. code-block:: python

    from cache_this import cache_this, FormatKey

    class UserProfile:
        def __init__(self, user_id):
            self.user_id = user_id

        @cache_this(cache_key=FormatKey("profile:{instance.user_id}"))
        def get_profile_data(self):
            return fetch_data(self.user_id)

This also works with `@classmethod` (where `cls` is used) and `@staticmethod`.

### Cache Invalidation

To invalidate a cached result, you can use the `invalidate` method on the decorated function:

.. code-block:: python

    # Invalidate the cache for specific arguments
    my_function.invalidate(1, 2)

### Refreshing the Cache

To force a cache refresh (i.e., recompute the result and update the cache):

.. code-block:: python

    result = my_function.refresh(1, 2)

Documentation
=============

### `cache_this` Decorator

**`cache_this(cache_key=None, timeout=3600, cache_alias='default')`**

This decorator caches the result of the decorated function using the specified cache alias, key, and timeout. It supports cache invalidation, refreshing, and custom cache key generation.

**Parameters:**

- `cache_key (str or CacheKey)`: The cache key or strategy (default: None).
- `timeout (int)`: Cache timeout in seconds (default: 3600).
- `cache_alias (str)`: The cache alias to use (default: 'default').

**Returns:**  
The wrapped function with caching applied.

**Example:**

.. code-block:: python

    @cache_this(timeout=120)
    def compute(x, y):
        return x + y

    result = compute(3, 4)

### Cache Key Classes

These classes define how cache keys are generated:

#### `CacheKey`

Abstract base class for defining cache key generation strategies. Subclasses must implement the `__call__` method.

**`__call__(self, kwargs: Dict[str, Any]) -> str`**

This method generates the cache key based on the provided keyword arguments.

#### `PrefixedKey`

Inherits from `CacheKey`. Prepends a specified prefix to the generated cache key.

**`__init__(self, prefix: str) -> None`**

Constructor for `PrefixedKey`.

- `prefix (str)`: The prefix to be added to the cache key.

**`__call__(self, kwargs: Dict[str, Any]) -> str`**

Generates the cache key with the prefix and provided arguments.

**Example:**

.. code-block:: python

    prefixed_key = PrefixedKey(prefix="my_prefix:")

    key = prefixed_key({"arg1": 1, "arg2": 2})
    # key would be "my_prefix:arg1=1:arg2=2"

#### `IgnoreRequestPrefixedKey`

Inherits from `PrefixedKey`. Excludes the 'request' argument from the cache key.

**`__call__(self, kwargs: Dict[str, Any]) -> str`**

Generates the cache key with the prefix, excluding 'request' argument.

**Example:**

.. code-block:: python

    from cache_this import cache_this, IgnoreRequestPrefixedKey

    # Use this in your views.py
    @cache_this(cache_key=IgnoreRequestPrefixedKey(prefix="user_data:"))
    def get_user_data(request, user_id):
        # Even if 'request' changes (e.g. different headers), 
        # the cache key will only depend on 'user_id'.
        return User.objects.get(id=user_id).data

    # This will generate a cache key like: "user_data:user_id=123"
    # The 'request' argument is completely ignored for key generation.

#### `FormatKey`

Formats a predefined string as the cache key using function arguments.

**`__init__(self, key: str) -> None`**

Constructor for `FormatKey`.

- `key (str)`: The formatted string to be used as the cache key.

**`__call__(self, kwargs: Dict[str, Any]) -> str`**

Generates the cache key by formatting the string with provided arguments.

**Example:**

.. code-block:: python

    format_key = FormatKey("user_{user_id}")

    key = format_key({"user_id": 456})
    # key would be "user_456"

### Cache Value Classes

These classes represent values that are cached or not cached:

#### `CacheValue`

Wraps a value intended for caching, allowing for a custom timeout to be specified.

**`__init__(self, value: Any, timeout: Optional[int] = None) -> None`**

Constructor for `CacheValue`.

- `value (any)`: The value to be cached.
- `timeout (int, optional)`: Cache timeout in seconds (default: None).

**Example:**

.. code-block:: python

    cached_value = CacheValue("some_data", timeout=300)

#### `NoCache`

Represents a value that should not be cached. Useful for cases where you want to skip caching despite using `cache_this`.

**`__init__(self, value: Optional[Any] = None) -> None`**

Constructor for `NoCache`.

- `value (any, optional)`: The value that should not be cached (default: None).

**Example:**

.. code-block:: python

    no_cache_value = NoCache("temporary_data")

Helper Functions
================

### `hashme`

Generates an MD5 hash for the given key.

**`hashme(k: Union[str, bytes]) -> str`**

**Parameters:**

- `k (str or bytes)`: The key to be hashed.

**Returns:**

- `str`: The hexadecimal MD5 hash of the key.

**Example:**

.. code-block:: python

    hash_key = hashme("my_cache_key")
    # hash_key would be the MD5 hash of "my_cache_key"


Contributing
============
Contributions are welcome! Feel free to open issues or submit pull requests on our GitHub repository: [https://github.com/forwalk-org/django_cache_this](https://github.com/forwalk-org/django_cache_this).

License
=======
MIT License

Author
======
**Maurizio** - maurizio@forwalk.org
