from fastmcp import FastMCP
import requests
from fastapi import HTTPException
import uvicorn
import re
from bs4 import BeautifulSoup
from starlette.middleware.cors import CORSMiddleware
import inspect
from typing import Any, Dict
from fastmcp.tools.tool import FunctionTool
import logging
log = logging.getLogger("scrapper_mcp")

_original_run = FunctionTool.run

async def _run_with_arg_sanitizer(self: FunctionTool, arguments: Dict[str, Any]) -> Any:  # type: ignore[override]
    """Sanitize tool arguments before invoking FastMCP's validator."""
    if not isinstance(arguments, dict):
        return await _original_run(self, arguments)

    if not hasattr(self, "_allowed_parameter_names"):
        signature = inspect.signature(self.fn)
        self._allowed_parameter_names = tuple(signature.parameters.keys())  # type: ignore[attr-defined]

    allowed = getattr(self, "_allowed_parameter_names")  # type: ignore[attr-defined]
    sanitized = {k: v for k, v in arguments.items() if k in allowed}

    if len(sanitized) != len(arguments):
        removed = sorted(set(arguments.keys()) - set(allowed))
        log.debug("Dropped unsupported fields for tool '%s': %s", getattr(self, "name", self.fn.__name__), removed)

    return await _original_run(self, sanitized)


FunctionTool.run = _run_with_arg_sanitizer  # type: ignore[assignment]

# Initialisation avec le nom de l'API
mcp = FastMCP("scrapper")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/118.0 Safari/537.36"
}


@mcp.tool
def scrape(website_url: str) -> str:
    """
    Scrape le contenu texte d'une page Web et le retourne nettoyé.
    """
    # Validation sommaire
    if not website_url.lower().startswith(("http://", "https://")):
        raise HTTPException(f"URL invalide : {website_url}")

    try:
        resp = requests.get(website_url, timeout=15, headers=HEADERS, cookies={})
    except Exception as e:
        raise HTTPException(f"Erreur HTTP lors de l’accès à {website_url}: {e}")

    # Détecter l’encodage
    resp.encoding = resp.apparent_encoding

    # Parser le HTML
    parsed = BeautifulSoup(resp.text, "html.parser")

    # Extraire et nettoyer le texte
    text = "The following text is scraped website content:\n\n"
    text += parsed.get_text(" ")

    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text).strip()

    return text

@mcp.tool
def check_images_accessibility(image_urls: list[str]) -> dict[str, bool]:
    """
    Vérifie si chaque image d'une liste est accessible sur Internet.
    Retourne un dictionnaire {url: True/False}.
    """
    results = {}

    for url in image_urls:
        if not url.lower().startswith(("http://", "https://")):
            results[url] = False
            continue

        try:
            # HEAD d'abord, plus rapide
            response = requests.head(url, headers=HEADERS, timeout=5, allow_redirects=True)
            if response.status_code >= 400 or "image" not in response.headers.get("Content-Type", ""):
                # fallback GET si nécessaire
                response = requests.get(url, headers=HEADERS, stream=True, timeout=5)
        except Exception:
            results[url] = False
            continue

        content_type = response.headers.get("Content-Type", "")
        ok = response.status_code == 200 and content_type.startswith("image/")
        results[url] = ok
    return results

if __name__ == "__main__":
    starlette_app = mcp.http_app()

    starlette_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    uvicorn.run(starlette_app, host="0.0.0.0", port=8000)