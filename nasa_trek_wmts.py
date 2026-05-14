#!/usr/bin/env python3
"""NASA Trek WMTS tile service - hardcoded sample.

NASA の Moon / Mars / Vesta Trek の WMTS エンドポイントから、地図タイル
画像の URL を生成し、必要に応じて画像をダウンロードするためのモジュール。

WMTS REST URL テンプレート:
    {endpoint}/1.0.0/{Style}/{TileMatrixSet}/{TileMatrix}/{TileRow}/{TileCol}.png

認証:
    クエリパラメータ ``api_key=YOUR_API_KEY`` を付与して認証する。
    （引数 ``api_key`` または環境変数 ``NASA_TREK_API_KEY`` で指定）

タイルグリッドについて:
    NASA Trek は全球をグローバル地理座標（plate carree, EPSG:4326）で
    タイル化している。
        - TileMatrix 0 = 横 2 タイル x 縦 1 タイル（各 256 px）
        - レベルが 1 上がるごとに列数・行数が 2 倍になる
    つまりズームレベル z では:
        列数 = 2^(z+1) 、 行数 = 2^z

ハードコードについて:
    各レイヤーの Style / TileMatrixSet / フォーマット等は、本来は各データの
    GetCapabilities (XML) を解析して取得する必要がある。本ファイルは「まずは
    ハードコード版」として、火星の Viking Color Mosaic を主対象に、既知の値を
    LAYERS に直接書き込んでいる。動的版にする際は各エントリの
    ``capabilities_url`` を ``xml.etree`` 等で解析して LAYERS を組み立てる。
"""

from __future__ import annotations

import argparse
import math
import os
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

TILE_SIZE = 256

# ---------------------------------------------------------------------------
# レイヤー定義（GetCapabilities XML から取得すべき値のハードコード版）
#
# 主対象: 火星 Viking Color Mosaic（capabilities 確認済みの既知値）。
# Moon / Vesta のエントリも併記するが、identifier 等は各 capabilities_url の
# GetCapabilities XML で確認したうえで利用すること。
# ---------------------------------------------------------------------------
LAYERS = {
    # --- 火星: Viking Color Mosaic（タスクで指定された主対象）---
    "mars_viking_color": {
        "body": "Mars",
        "endpoint": (
            "https://trek.nasa.gov/tiles/Mars/EQ/"
            "Mars_Viking_MDIM21_ClrMosaic_global_232m"
        ),
        "capabilities_url": (
            "https://trek.nasa.gov/tiles/Mars/EQ/"
            "Mars_Viking_MDIM21_ClrMosaic_global_232m/1.0.0/WMTSCapabilities.xml"
        ),
        "style": "default",
        "tile_matrix_set": "default028mm",
        "image_format": "png",
        "max_zoom": 7,
    },
    # --- 月: LRO LROC WAC Global Mosaic ---
    "moon_lroc_wac": {
        "body": "Moon",
        "endpoint": (
            "https://trek.nasa.gov/tiles/Moon/EQ/"
            "Moon_LRO_LROC-WAC_Mosaic_global_303ppd_v02"
        ),
        "capabilities_url": (
            "https://trek.nasa.gov/tiles/Moon/EQ/"
            "Moon_LRO_LROC-WAC_Mosaic_global_303ppd_v02/1.0.0/WMTSCapabilities.xml"
        ),
        "style": "default",
        "tile_matrix_set": "default028mm",
        "image_format": "png",
        "max_zoom": 7,
    },
    # --- ベスタ: Dawn HAMO Color Shade Global ---
    "vesta_dawn_hamo": {
        "body": "Vesta",
        "endpoint": (
            "https://trek.nasa.gov/tiles/Vesta/EQ/"
            "Vesta_Dawn_HAMO_ClrShade_DLR_Global_64ppd"
        ),
        "capabilities_url": (
            "https://trek.nasa.gov/tiles/Vesta/EQ/"
            "Vesta_Dawn_HAMO_ClrShade_DLR_Global_64ppd/1.0.0/WMTSCapabilities.xml"
        ),
        "style": "default",
        "tile_matrix_set": "default028mm",
        "image_format": "png",
        "max_zoom": 6,
    },
}

API_KEY_ENV = "NASA_TREK_API_KEY"


class TrekWMTSError(Exception):
    """このモジュール内で発生するエラーの基底クラス。"""


def get_layer(layer_id: str) -> dict:
    """レイヤー定義を返す。未知の ID の場合は TrekWMTSError を送出する。"""
    try:
        return LAYERS[layer_id]
    except KeyError:
        known = ", ".join(sorted(LAYERS))
        raise TrekWMTSError(
            f"unknown layer_id {layer_id!r}. available: {known}"
        ) from None


def latlon_to_tile_indices(lat: float, lon: float, zoom: int) -> tuple[int, int]:
    """緯度・経度・ズームレベルを WMTS の (TileRow, TileCol) に変換する。

    NASA Trek のグローバル地理座標グリッド（レベル 0 = 2x1 タイル）前提。
    経度は -180..180 に正規化し、緯度は -90..90 にクランプする。
    """
    if zoom < 0:
        raise TrekWMTSError(f"zoom must be >= 0, got {zoom}")

    n_cols = 2 ** (zoom + 1)
    n_rows = 2 ** zoom

    # 経度を -180..180 に正規化、緯度を -90..90 にクランプ。
    lon = ((lon + 180.0) % 360.0) - 180.0
    lat = max(-90.0, min(90.0, lat))

    col = int(math.floor((lon + 180.0) / 360.0 * n_cols))
    row = int(math.floor((90.0 - lat) / 180.0 * n_rows))

    # 端（lon == 180 / lat == -90）がグリッド外を指さないようにクランプ。
    col = min(col, n_cols - 1)
    row = min(row, n_rows - 1)
    return row, col


def _resolve_api_key(api_key: str | None) -> str | None:
    """引数 -> 環境変数の順で api_key を解決する。無ければ None。"""
    if api_key:
        return api_key
    return os.environ.get(API_KEY_ENV)


def build_tile_url(
    layer_id: str,
    lat: float,
    lon: float,
    zoom: int,
    api_key: str | None = None,
) -> str:
    """指定した天体レイヤー・緯度経度・ズームレベルのタイル画像 URL を生成する。

    Parameters
    ----------
    layer_id : LAYERS のキー（例: "mars_viking_color"）。
    lat, lon : 緯度・経度（度）。
    zoom     : ズームレベル（TileMatrix）。
    api_key  : 認証キー。省略時は環境変数 NASA_TREK_API_KEY を参照する。

    Returns
    -------
    タイル画像の完全な URL（api_key があればクエリパラメータとして付与）。
    """
    layer = get_layer(layer_id)
    if zoom > layer["max_zoom"]:
        raise TrekWMTSError(
            f"zoom {zoom} exceeds max_zoom {layer['max_zoom']} "
            f"for layer {layer_id!r}"
        )

    row, col = latlon_to_tile_indices(lat, lon, zoom)
    url = (
        f"{layer['endpoint']}/1.0.0/{layer['style']}/"
        f"{layer['tile_matrix_set']}/{zoom}/{row}/{col}.{layer['image_format']}"
    )

    key = _resolve_api_key(api_key)
    if key:
        url = f"{url}?{urlencode({'api_key': key})}"
    return url


def download_tile(
    layer_id: str,
    lat: float,
    lon: float,
    zoom: int,
    dest_path: str | None = None,
    api_key: str | None = None,
    timeout: float = 30.0,
) -> str:
    """タイル画像をダウンロードしてローカルに保存し、保存先パスを返す。

    dest_path 省略時は ``{layer_id}_z{zoom}_r{row}_c{col}.{ext}`` に保存する。
    """
    layer = get_layer(layer_id)
    url = build_tile_url(layer_id, lat, lon, zoom, api_key=api_key)

    if dest_path is None:
        row, col = latlon_to_tile_indices(lat, lon, zoom)
        dest_path = (
            f"{layer_id}_z{zoom}_r{row}_c{col}.{layer['image_format']}"
        )

    request = Request(url, headers={"User-Agent": "nasa-trek-wmts-sample/1.0"})
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
    except URLError as exc:
        raise TrekWMTSError(f"failed to download tile from {url}: {exc}") from exc

    with open(dest_path, "wb") as fh:
        fh.write(data)
    return dest_path


def _build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="NASA Trek WMTS tile URL generator / downloader (sample)."
    )
    parser.add_argument(
        "layer_id",
        nargs="?",
        help=f"layer id. one of: {', '.join(sorted(LAYERS))}",
    )
    parser.add_argument("--lat", type=float, help="latitude in degrees")
    parser.add_argument("--lon", type=float, help="longitude in degrees")
    parser.add_argument("--zoom", type=int, help="zoom level (TileMatrix)")
    parser.add_argument(
        "--api-key",
        default=None,
        help=f"API key (falls back to ${API_KEY_ENV})",
    )
    parser.add_argument(
        "--download",
        metavar="PATH",
        nargs="?",
        const="",
        default=None,
        help="download the tile; optional output path",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="list available layers and exit",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_arg_parser()
    args = parser.parse_args(argv)

    if args.list:
        for layer_id in sorted(LAYERS):
            layer = LAYERS[layer_id]
            print(f"{layer_id}\t({layer['body']}, max_zoom={layer['max_zoom']})")
        return 0

    if not args.layer_id or args.lat is None or args.lon is None or args.zoom is None:
        parser.error("layer_id, --lat, --lon and --zoom are required")

    try:
        url = build_tile_url(
            args.layer_id, args.lat, args.lon, args.zoom, api_key=args.api_key
        )
        print(url)
        if args.download is not None:
            dest = download_tile(
                args.layer_id,
                args.lat,
                args.lon,
                args.zoom,
                dest_path=args.download or None,
                api_key=args.api_key,
            )
            print(f"saved: {dest}")
    except TrekWMTSError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
