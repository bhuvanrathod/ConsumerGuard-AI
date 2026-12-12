"""
web.py
------
Serves the React website from the same server as the API.

The source is in frontend/react/src/. `npm run build` writes the files served
here to frontend/react/dist/, so running the application needs only Python.

Every page address returns index.html; React draws the page in the browser.
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

WEB_DIR = Path(__file__).resolve().parent.parent / "frontend" / "react" / "dist"

# Addresses the website knows. Anything else gets the page with a 404 status.
PAGES = {
    "", "assistant", "sources", "guidance", "about", "login", "signup", "account",
    "admin", "admin/login", "admin/documents", "admin/maintenance",
    "admin/diagnostics", "admin/users",
}

# Only the site's own files may run or load; this limits the harm of any injected markup.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; "
        "frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}

# Windows may map .js to text/plain in its registry, which browsers refuse to run.
_MEDIA_TYPES = {".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml"}


class _Assets(StaticFiles):
    def file_response(self, full_path, *args, **kwargs):
        response = super().file_response(full_path, *args, **kwargs)
        media_type = _MEDIA_TYPES.get(Path(full_path).suffix.lower())
        if media_type:
            response.headers["Content-Type"] = f"{media_type}; charset=utf-8"
        response.headers.update(SECURITY_HEADERS)
        # Revalidate each time, so an updated file is picked up immediately.
        response.headers["Cache-Control"] = "no-cache"
        return response


def mount(app: FastAPI) -> None:
    """Add the website. Call after every API route has been defined."""
    if not (WEB_DIR / "index.html").is_file():
        raise RuntimeError(
            "The website has not been built. Run:  cd frontend/react && npm install && npm run build"
        )
    app.mount("/assets", _Assets(directory=WEB_DIR / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def page(path: str, request: Request):
        path = path.strip("/")
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Not found")
        if path == "favicon.ico":
            return FileResponse(WEB_DIR / "assets" / "logo.svg", media_type="image/svg+xml")
        return FileResponse(
            WEB_DIR / "index.html",
            status_code=200 if path in PAGES else 404,
            media_type="text/html; charset=utf-8",
            headers={**SECURITY_HEADERS, "Cache-Control": "no-cache"},
        )
