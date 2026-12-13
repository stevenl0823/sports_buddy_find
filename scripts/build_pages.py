"""Build the static guest demo or point signed-in players to an HTTPS API."""

import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

WEB = Path(__file__).resolve().parents[1] / "src" / "web"


def build_pages(target: Path, api_origin: str) -> None:
    origin = api_origin.strip().rstrip("/")
    if origin:
        url = urlsplit(origin)
        if (
            url.scheme != "https" or not url.hostname or url.username is not None
            or url.path or url.query or url.fragment or url.netloc != url.hostname
        ):
            raise ValueError("RALLY_API_ORIGIN must be a bare HTTPS origin such as https://api.example.org")
    target.mkdir(parents=True, exist_ok=True)
    for asset in WEB.iterdir():
        if asset.suffix in {".js", ".css"}:
            shutil.copyfile(asset, target / asset.name)
    html = (WEB / "index.html").read_text(encoding="utf-8")
    (target / "index.html").write_text(html.replace('"/static/', '"./'), encoding="utf-8")
    if origin:
        config = {"mode": "live", "apiOrigin": origin}
        (target / "runtime.js").write_text(
            f"window.RALLY_RUNTIME = {json.dumps(config)};\n", encoding="utf-8"
        )
    (target / ".nojekyll").touch()


if __name__ == "__main__":
    build_pages(Path("_site"), os.getenv("RALLY_API_ORIGIN", ""))
