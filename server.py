from fastmcp import FastMCP
import requests
from fastapi import HTTPException
import uvicorn
import re
from bs4 import BeautifulSoup
from starlette.middleware.cors import CORSMiddleware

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

if __name__ == "__main__":
    starlette_app = mcp.streamable_http_app()

    starlette_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    uvicorn.run(starlette_app, host="0.0.0.0", port=8000)