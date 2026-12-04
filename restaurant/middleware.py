"""Lightweight security and cache response headers middleware."""


class SecurityHeadersMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=(), interest-cohort=()",
        )
        response.setdefault("Cross-Origin-Opener-Policy", "same-origin")

        if request.path.startswith("/admin/"):
            response["Cache-Control"] = "no-store, no-cache, must-revalidate, private"

        return response
