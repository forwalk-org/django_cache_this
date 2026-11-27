__all__ = (
    'CacheMiss', 'CacheValue', 'NoCache', 'cache_this',
    'hashme', 'invalidate_key', 'CacheError',
    'CacheKey', 'FormatKey', 'PrefixedKey',
    'IgnoreRequestPrefixedKey'
)

import logging
import functools
import hashlib
import inspect
from urllib.parse import quote
from typing import Any, Callable, Dict, Optional, Tuple, Union
from django.core.cache import CacheHandler, caches
from django.http import HttpResponse
from django.conf import settings

logger = logging.getLogger(__name__)

CACHE_ALIAS: str = getattr(settings, 'CACHE_THIS_ALIAS', 'default')
CACHE_TIMEOUT: int = getattr(settings, 'CACHE_THIS_TIMEOUT', 3600)
DISABLED: bool = getattr(settings, 'CACHE_THIS_DISABLED', False)


class CacheError(Exception):
    """
    Represents an error that occurred during caching operations.

    This exception is raised when unexpected issues arise while interacting
    with the cache backend.
    """
    pass


class CacheMiss:
    """
    Signifies that a requested key was not found in the cache.

    This object is returned by the `cache_this` decorator when the decorated
    function needs to be executed as the cache entry is missing.
    """
    pass


class CacheKey:
    """
    Abstract base class for defining cache key generation strategies.

    Subclasses implement the `__call__` method to construct the cache key
    based on function arguments and keyword arguments.
    """
    def __call__(self, ** kwargs: Dict[str, Any]) -> str:
        raise NotImplementedError


class PrefixedKey(CacheKey):
    """
    Adds a prefix to the generated cache key for organization.

    This class inherits from `CacheKey` and prepends a specified prefix to the
    cache key generated based on function arguments and keyword arguments.
    """
    def __init__(self, prefix: str) -> None:
        """
        Constructor for PrefixedKey.

        Args:
            prefix (str): The prefix to be added to the cache key.
        """
        self.prefix = prefix

    def __call__(self, **kwargs: Dict[str, Any]) -> str:
        """
        Generates the cache key with the prefix and provided arguments.

        Args:
            kwargs (dict): Keyword arguments passed to the decorated function.

        Returns:
            str: The generated cache key.
        """
        cache_key = ":".join([quote("{}={}".format(k, str(v))) for k, v in sorted(kwargs.items())])
        return self.prefix + cache_key


class IgnoreRequestPrefixedKey(PrefixedKey):
    """
    PrefixedKey that excludes the 'request' argument from cache key.

    This class inherits from `PrefixedKey` and specifically avoids including
    the `request` argument from the Django request object in the generated
    cache key. This is useful for caching functions that take a request object
    but the request details shouldn't affect the cache behavior.
    """
    def __call__(self, **kwargs: Dict[str, Any]) -> str:
        """
        Generates the cache key with the prefix, excluding 'request' argument.

        Args:
            kwargs (dict): Keyword arguments passed to the decorated function.

        Returns:
            str: The generated cache key.
        """
        cache_key = ":".join([
            quote("{}={}".format(k, str(v)))
            for k, v in sorted(kwargs.items())
            if not k == 'request'
        ])
        return self.prefix + cache_key


class FormatKey(CacheKey):
    """
    CacheKey that formats a predefined key with function arguments.

    This class allows using a formatted string as a cache key, where the
    placeholders in the string are replaced by the function's keyword arguments.
    """
    def __init__(self, key: str) -> None:
        """
        Constructor for FormatKey.

        Args:
            key (str): The formatted string to be used as the cache key.
        """
        self.key = key

    def __call__(self, **kwargs: Dict[str, Any]) -> str:
        """
        Generates the cache key by formatting the string with provided arguments.

        Args:
            kwargs (dict): Keyword arguments passed to the decorated function.

        Returns:
            str: The generated cache key.
        """
        return self.key.format(**kwargs)


class CacheValue:
    """
    Represents a value to be cached with an optional timeout.

    This class wraps a value intended for caching, allowing for a custom
    timeout to be specified for the cache entry.
    """
    def __init__(self, value: Any, timeout: Optional[int] = None) -> None:
        """
        Constructor for CacheValue.

        Args:
            value (any): The value to be cached.
            timeout (int, optional): The cache timeout in seconds. Defaults to None.
        """
        self.value = value
        self.timeout = timeout


class NoCache(CacheValue):
    """
    Represents a value that should not be cached.

    This class is used to signal that a return value from a function should
    not be cached, despite being decorated with `cache_this`.
    """
    def __init__(self, value: Optional[Any] = None) -> None:
        """
        Constructor for NoCache.

        Args:
            value (any, optional): The value that should not be cached. Defaults to None.
        """
        self.value = value
        self.timeout = None


def hashme(k: Union[str, bytes]) -> str:
    """
    Generates a MD5 hash for the given key.

    Args:
        k (str or bytes): The key to be hashed.

    Returns:
        str: The hexadecimal MD5 hash of the key.
    """
    if isinstance(k, str):
        k = k.encode('utf-8')
    return hashlib.md5(k).hexdigest()


def cache_this(
    cache_key: Optional[Union[str, CacheKey]] = None,
    timeout: int = CACHE_TIMEOUT,
    cache_alias: str = CACHE_ALIAS
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """
    Decorator that caches the result of the decorated function.

    This decorator caches the result of the decorated function using the specified
    cache alias, key, and timeout. It allows for cache invalidation, refreshing,
    and custom cache key generation.

    Args:
        timeout (int, optional): Cache timeout in seconds. Defaults to CACHE_TIMEOUT.
        cache_key (str or CacheKey, optional): The cache key or strategy. Defaults to None.
        cache_alias (str, optional): The cache alias to use. Defaults to CACHE_ALIAS.

    Note:
        When used on instance methods, the 'self' argument is automatically
        captured and made available as 'instance' for cache key generation.
        This allows using `FormatKey("...{instance.id}...")` to generate
        instance-specific cache keys.

    Returns:
        function: The wrapped function with caching applied.
    """
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        signature = inspect.signature(func)
        default_kw = {
            name: parameter.default
            for name, parameter in signature.parameters.items()
            if not parameter.default == inspect._empty
        }
        argnames = list(signature.parameters.keys())
        cache_fn = cache_key or PrefixedKey(prefix='_cacheThis:' + func.__qualname__)

        def make_key(args: Tuple[Any, ...], kwargs: Dict[str, Any]) -> str:
            """
            Generates the cache key for the function call.

            Args:
                args (tuple): Positional arguments passed to the function.
                kwargs (dict): Keyword arguments passed to the function.

            Returns:
                str: The generated cache key.
            """
            if isinstance(cache_fn, str):
                return cache_fn

            argdict = dict(zip(argnames[:len(args)], args))
            kwdict = default_kw.copy()
            kwdict.update(argdict)
            kwdict.update(kwargs)
            if 'self' in kwdict:
                kwdict['instance'] = kwdict.pop('self')
            return cache_fn(**kwdict)

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            """
            Wrapper function that handles caching logic.

            Args:
                *args: Positional arguments passed to the decorated function.
                **kwargs: Keyword arguments passed to the decorated function.

            Returns:
                any: The result of the decorated function, potentially from cache.
            """
            refresh_cache = kwargs.pop('_refresh', False)
            logger.debug('Calling cached function "%s" using cache alias "%s".', func.__name__, cache_alias)
            cache = caches[cache_alias]
            key = make_key(args, kwargs)
            hashkey = hashme(key)
            logger.debug('Generated cache key: %s, hash: %s', key, hashkey)

            if DISABLED or refresh_cache:
                logger.debug('Caching disabled or refresh requested for key: %s', key)
                cache_value = CacheMiss()
            else:
                cache_value = cache.get(hashkey, CacheMiss())

            if not isinstance(cache_value, (CacheMiss, CacheValue)):
                logger.debug('Cache hit for key: %s. Returning cached value.', key)
                return cache_value

            if isinstance(cache_value, CacheMiss):
                logger.debug('Cache miss for key: %s. Calling function "%s".', key, func.__name__)
                cache_value = func(*args, **kwargs)

                if isinstance(cache_value, NoCache):
                    logger.debug('Received NoCache value from function "%s". Skipping cache storage.', func.__name__)
                    return cache_value.value

            if isinstance(cache_value, CacheValue):
                logger.debug('Caching custom CacheValue for key: %s with timeout: %s seconds.', key, cache_value.timeout)
                if not DISABLED:
                    cache.set(hashkey, cache_value.value, cache_value.timeout)
                return cache_value.value

            if isinstance(cache_value, HttpResponse):
                logger.debug('Received HttpResponse from function "%s". Attempting to render.', func.__name__)
                if hasattr(cache_value, 'render') and callable(cache_value.render):
                    cache_value.render()

            if not DISABLED:
                logger.debug('Storing value in cache with key: %s for timeout: %s seconds.', key, timeout)
                cache.set(hashkey, cache_value, timeout)

            return cache_value

        def invalidate(*args: Any, **kwargs: Any) -> None:
            """
            Invalidates the cache for the given function call.

            Args:
                *args: Positional arguments passed to the decorated function.
                **kwargs: Keyword arguments passed to the decorated function.
            """
            cache = caches[cache_alias]
            key = make_key(args, kwargs)
            logger.debug('Invalidating cache for key: %s', key)
            cache.delete(hashme(key))

        def touch(*args: Any, **kwargs: Any) -> bool:
            """
            Refreshes the cache for the function call without recomputing.

            Args:
                *args: Positional arguments passed to the decorated function.
                **kwargs: Keyword arguments passed to the decorated function.

            Returns:
                bool: Whether the cache entry was successfully refreshed.
            """
            cache = caches[cache_alias]
            key = make_key(args, kwargs)
            logger.debug('Touching cache for key: %s', key)
            return cache.touch(hashme(key))

        def refresh(*args: Any, **kwargs: Any) -> Any:
            """
            Forces a cache refresh by invalidating and then recomputing the function.

            Args:
                *args: Positional arguments passed to the decorated function.
                **kwargs: Keyword arguments passed to the decorated function.

            Returns:
                any: The newly computed result of the decorated function.
            """
            key = make_key(args, kwargs)
            logger.debug('Refreshing cache for key: %s', key)
            invalidate(*args, **kwargs)
            return wrapper(*args, **kwargs)

        wrapper.invalidate = invalidate
        wrapper.touch = touch
        wrapper.refresh = refresh

        return wrapper
    return decorator

