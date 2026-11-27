from django.test import TestCase
from django.core.cache import caches
from cache_this.handlers import cache_this, NoCache, FormatKey, IgnoreRequestPrefixedKey

class EdgeCaseTests(TestCase):

    def setUp(self):
        self.cache = caches['default']
        self.cache.clear()

    def test_special_characters_in_args(self):
        """Test that special characters in arguments are handled correctly in the cache key."""
        
        num_calls = 0
        @cache_this()
        def special_char_func(text):
            nonlocal num_calls
            num_calls += 1
            return text.upper()

        cases = [
            "hello world",
            "emoji 🚀",
            "quotes ' and \"",
            "slashes / and \\",
            "unicode ñ á ç",
            "url http://example.com/page?query=1",
            "spaces   multiple",
        ]

        for case in cases:
            # First call
            self.assertEqual(special_char_func(case), case.upper())
            # Second call (should be cached)
            self.assertEqual(special_char_func(case), case.upper())
        
        self.assertEqual(num_calls, len(cases))

    def test_mutable_arguments_as_strings(self):
        """
        Test that mutable arguments like lists/dicts are converted to strings for the key.
        Note: This is a limitation of the default PrefixedKey which uses str(v).
        """
        num_calls = 0
        @cache_this()
        def mutable_func(data):
            nonlocal num_calls
            num_calls += 1
            return len(data)

        d1 = [1, 2, 3]
        d2 = [1, 2, 3] # Same content, different object
        
        self.assertEqual(mutable_func(d1), 3)
        self.assertEqual(num_calls, 1)
        
        # d2 should hit cache because str([1,2,3]) == str([1,2,3])
        self.assertEqual(mutable_func(d2), 3)
        self.assertEqual(num_calls, 1)

    def test_changing_default_arguments(self):
        """Test that default arguments are captured and included in the key."""
        num_calls = 0
        
        @cache_this()
        def default_func(x, y=10):
            nonlocal num_calls
            num_calls += 1
            return x + y

        self.assertEqual(default_func(5), 15) # x=5, y=10 (default)
        self.assertEqual(num_calls, 1)
        
        self.assertEqual(default_func(5, 10), 15) # x=5, y=10 (explicit)
        self.assertEqual(num_calls, 1) # Should hit cache

        self.assertEqual(default_func(5, 20), 25) # x=5, y=20
        self.assertEqual(num_calls, 2)

    def test_nocache_with_different_values(self):
        """Test NoCache with various return types."""
        @cache_this()
        def return_none():
            return NoCache(None)
        
        @cache_this()
        def return_list():
            return NoCache([1, 2, 3])

        self.assertIsNone(return_none())
        self.assertEqual(return_list(), [1, 2, 3])

    def test_format_key_edge_cases(self):
        """Test FormatKey with various patterns."""
        fk = FormatKey("fixed_key")
        self.assertEqual(fk(any_arg="ignored"), "fixed_key")
        
        fk_partial = FormatKey("key:{a}")
        self.assertEqual(fk_partial(a="val", b="ignored"), "key:val")
        
        # Test with missing keys in FormatKey - should raise KeyError (expected behavior)
        with self.assertRaises(KeyError):
            fk_partial(not_a="oops")
