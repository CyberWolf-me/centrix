"""The map's own files (tiles, label fonts, icons), served from `geo/` so the map needs no
outside host. The tiles file is read by the browser in pieces through HTTP range requests,
which Starlette's FileResponse answers with 206 Partial Content.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.market.places import geo_dir

router = APIRouter()

MEDIA_TYPES = {
    ".pmtiles": "application/octet-stream",
    ".pbf": "application/x-protobuf",
    ".png": "image/png",
    ".json": "application/json",
}


@router.get("/geo/{path:path}", include_in_schema=False)
def geo_file(path: str) -> FileResponse:
    root = geo_dir().resolve()
    file = (root / path).resolve()
    media_type = MEDIA_TYPES.get(file.suffix)
    if media_type is None or not file.is_relative_to(root) or not file.is_file():
        raise HTTPException(404)
    # The files only change when the data is rebuilt; a day of caching is safe.
    return FileResponse(
        file, media_type=media_type, headers={"Cache-Control": "public, max-age=86400"}
    )
