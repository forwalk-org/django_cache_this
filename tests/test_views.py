from django.test import TestCase, RequestFactory
from django.http import HttpResponse
from django.views import View
from django.template.response import TemplateResponse
from cache_this.handlers import cache_this, IgnoreRequestPrefixedKey, FormatKey
from django.core.cache import caches

class MockTemplateResponse(HttpResponse):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.rendered = False
    def render(self):
        self.rendered = True
        self.content = b"Rendered Content"
        return self

class FunctionalViewTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.cache = caches['default']
        self.cache.clear()

    def test_functional_view_caching(self):
        """Test caching on a simple functional view."""
        num_calls = 0
        
        @cache_this(cache_key=IgnoreRequestPrefixedKey(prefix="view:"))
        def my_view(request, param):
            nonlocal num_calls
            num_calls += 1
            return HttpResponse(f"Param: {param}")

        request1 = self.factory.get('/some-path/')
        request2 = self.factory.get('/another-path/') # Key ignores request, so same param should hit cache
        
        resp1 = my_view(request1, "abc")
        self.assertEqual(resp1.content, b"Param: abc")
        self.assertEqual(num_calls, 1)

        resp2 = my_view(request2, "abc")
        self.assertEqual(resp2.content, b"Param: abc")
        self.assertEqual(num_calls, 1) # Cache hit

        resp3 = my_view(request1, "def")
        self.assertEqual(resp3.content, b"Param: def")
        self.assertEqual(num_calls, 2) # Cache miss

class ClassBasedViewTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.cache = caches['default']
        self.cache.clear()

    def test_cbv_method_caching(self):
        """Test caching a method in a Class-Based View."""
        
        class MyView(View):
            num_calls = 0
            
            @cache_this(cache_key=FormatKey("cbv:{instance.id}:{p}"))
            def get(self, request, p):
                self.__class__.num_calls += 1
                return HttpResponse(f"CBV Param: {p}")

        view_inst = MyView()
        view_inst.id = "my-unique-id"
        
        request = self.factory.get('/')
        
        resp1 = view_inst.get(request, "foo")
        self.assertEqual(resp1.content, b"CBV Param: foo")
        self.assertEqual(MyView.num_calls, 1)

        resp2 = view_inst.get(request, "foo")
        self.assertEqual(resp2.content, b"CBV Param: foo")
        self.assertEqual(MyView.num_calls, 1) # Cache hit

class TemplateResponseTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.cache = caches['default']
        self.cache.clear()

    def test_template_response_rendering(self):
        """
        Test that TemplateResponse is handled. 
        Note: cache_this calls .render() on HttpResponse if it has it.
        """
        @cache_this()
        def my_template_view(request):
            return MockTemplateResponse()

        request = self.factory.get('/')
        resp = my_template_view(request)
        
        # Verify render was called before caching
        self.assertTrue(resp.rendered)
        self.assertEqual(resp.content, b"Rendered Content")
