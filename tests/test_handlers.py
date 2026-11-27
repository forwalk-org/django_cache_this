from django.test import TestCase
from django.core.cache import caches
from django.http import HttpResponse
from cache_this.handlers import cache_this, CacheMiss, CacheValue, NoCache, PrefixedKey, FormatKey, IgnoreRequestPrefixedKey, CacheError

class CacheThisTests(TestCase):

    def setUp(self):
        self.cache = caches['default']
        self.cache.clear()

    def test_basic_caching(self):
        """Test that a function result is cached and retrieved correctly."""
        
        # Store num of call of cached function
        num_of_call = 0
        
        @cache_this(timeout=60)
        def sample_function(x, y):
            nonlocal num_of_call
            num_of_call += 1
            return x + y

        # First call should execute the function and cache the result
        result1 = sample_function(1, 2)
        self.assertEqual(num_of_call, 1)
        self.assertEqual(result1, 3)

        # The cache should now store the result, so a subsequent call should retrieve it
        result2 = sample_function(1, 2)
        self.assertEqual(num_of_call, 1)
        self.assertEqual(result2, 3)

    def test_cache_miss(self):
        """Test that a cache miss causes the function to be called again."""

        # Store num of call of cached function
        num_of_call = 0
        
        @cache_this(timeout=60)
        def sample_function(x, y):
            nonlocal num_of_call
            num_of_call += 1
            return x + y

        # Clear the cache to simulate a cache miss
        self.cache.clear()

        # Function should be executed again due to cache miss
        result = sample_function(1, 2)
        self.assertEqual(num_of_call, 1)
        self.assertEqual(result, 3)

    def test_cache_invalidation(self):
        """Test that the cache can be invalidated."""

        # Store num of call of cached function
        num_of_call = 0
        
        @cache_this(timeout=60)
        def sample_function(x, y):
            nonlocal num_of_call
            num_of_call += 1
            return x + y

        result = sample_function(1, 2)
        self.assertEqual(num_of_call, 1)
        self.assertEqual(result, 3)
        sample_function.invalidate(1, 2)
        result = sample_function(1, 2)
        self.assertEqual(num_of_call, 2)
        self.assertEqual(result, 3)


    def test_cache_refresh(self):
        """Test that forcing a cache refresh recomputes the value."""

        # Store num of call of cached function
        num_of_call = 0
        
        @cache_this(timeout=60)
        def sample_function(x, y):
            nonlocal num_of_call
            num_of_call += 1
            return x + y

        # First call to cache the value
        result1 = sample_function(1, 2)

        # Forcing a refresh should recompute the result
        result2 = sample_function(1, 2, _refresh=True)
        self.assertEqual(result2, 3)

    def test_no_cache(self):
        """Test that NoCache skips caching."""

        num_of_call = 0

        @cache_this(timeout=60)
        def sample_function(x, y):
            nonlocal num_of_call
            num_of_call += 1
            return NoCache(x + y)

        result1 = sample_function(1, 2)
        self.assertEqual(num_of_call, 1)

        # The result should        # Calling the wrapper's .refresh method should force a re-execution and cache update
        result3 = sample_function.refresh(1, 2)
        self.assertEqual(result3, 3)
        self.assertEqual(num_of_call, 2)

    def test_custom_cache_key(self):
        """Test caching with a custom cache key."""

        @cache_this(cache_key="custom_key")
        def sample_function(x, y):
            return x + y

        result1 = sample_function(1, 2)

        # The cache should now store the result under the hashed custom key
        result2 = sample_function(1, 2)
        self.assertEqual(result2, 3)
        from cache_this.handlers import hashme
        self.assertEqual(self.cache.get(hashme("custom_key")), 3)

    def test_prefixed_cache_key(self):
        """Test caching with a prefixed cache key."""

        prefixed_key = PrefixedKey(prefix="my_prefix:")

        @cache_this(cache_key=prefixed_key)
        def sample_function(x, y):
            return x + y

        result = sample_function(1, 2)
        self.assertEqual(result, 3)

        # The cache key should include the prefix
        cache_key = prefixed_key(x=1, y=2)
        from cache_this.handlers import hashme
        self.assertEqual(self.cache.get(hashme(cache_key)), 3)

    def test_ignore_request_prefixed_key(self):
        """Test caching with a key that ignores the 'request' argument."""

        ignore_request_key = IgnoreRequestPrefixedKey(prefix="data:")

        @cache_this(cache_key=ignore_request_key)
        def sample_function(request, user_id):
            return user_id

        result = sample_function("dummy_request", 123)
        self.assertEqual(result, 123)

        # The cache key should not include the 'request' argument
        cache_key = ignore_request_key(request="dummy_request", user_id=123)
        from cache_this.handlers import hashme
        self.assertEqual(self.cache.get(hashme(cache_key)), 123)

    def test_format_key(self):
        """Test caching with a format-based key."""

        format_key = FormatKey("user_{user_id}")

        @cache_this(cache_key=format_key)
        def sample_function(user_id):
            return user_id

        result = sample_function(456)
        self.assertEqual(result, 456)

        # The cache key should be generated using the format string
        cache_key = format_key(user_id=456)
        from cache_this.handlers import hashme
        self.assertEqual(self.cache.get(hashme(cache_key)), 456)

    def test_http_response_caching(self):
        """Test that HttpResponse objects are cached correctly."""

        @cache_this(timeout=60)
        def sample_view():
            return HttpResponse("Hello, World!")

        response = sample_view()
        self.assertEqual(response.content, b"Hello, World!")

        # The response should be cached and returned from cache
        cached_response = sample_view()
        self.assertEqual(cached_response.content, b"Hello, World!")

    def test_cache_error(self):
        """Test that CacheError is raised for cache-related issues."""

        @cache_this(timeout=60)
        def sample_function(x, y):
            raise CacheError("Cache failure")

        with self.assertRaises(CacheError):
            sample_function(1, 2)


class ClassMethodTests(TestCase):

    def setUp(self):
        self.cache = caches['default']
        self.cache.clear()

    def test_instance_method_caching(self):
        """Test that an instance method result is cached."""
        
        class MyClass:
            def __init__(self):
                self.count = 0
            
            @cache_this()
            def get_val(self, x):
                self.count += 1
                return x
        
        obj = MyClass()
        self.assertEqual(obj.get_val(1), 1)
        self.assertEqual(obj.count, 1)
        
        # Second call should be cached
        self.assertEqual(obj.get_val(1), 1)
        self.assertEqual(obj.count, 1)

    def test_different_instances_different_keys(self):
        """Test that different instances have different cache keys."""
        
        class MyNumberedClass:
            def __init__(self, num):
                self.num = num
                self.count = 0
            def __str__(self):
                return f"Obj({self.num})"
            
            @cache_this()
            def get_val(self, x):
                self.count += 1
                return x + self.num

        obj1 = MyNumberedClass(1)
        obj2 = MyNumberedClass(2)
        
        self.assertEqual(obj1.get_val(10), 11)
        self.assertEqual(obj1.count, 1)
        
        # obj2 should NOT hit obj1's cache because str(obj) is different
        self.assertEqual(obj2.get_val(10), 12)
        self.assertEqual(obj2.count, 1)

    def test_format_key_with_instance(self):
        """Test using FormatKey to access instance attributes."""
        
        class MyData:
            def __init__(self, uid):
                self.uid = uid
            
            @cache_this(cache_key=FormatKey("data:{instance.uid}:{v}"))
            def compute(self, v):
                return f"{self.uid}-{v}"

        obj = MyData("abc")
        from cache_this.handlers import hashme
        
        self.assertEqual(obj.compute(1), "abc-1")
        
        # Verify manual key generation
        expected_key = "data:abc:1"
        self.assertEqual(self.cache.get(hashme(expected_key)), "abc-1")

    def test_class_method_caching(self):
        """Test that @classmethod is cached correctly."""
        
        class MyStatic:
            count = 0
            @classmethod
            @cache_this()
            def get_info(cls, x):
                cls.count += 1
                return x
        
        self.assertEqual(MyStatic.get_info(5), 5)
        self.assertEqual(MyStatic.count, 1)
        
        # Shared cache for all "calls" to the class method
        self.assertEqual(MyStatic.get_info(5), 5)
        self.assertEqual(MyStatic.count, 1)

