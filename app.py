from flask import Flask, request, jsonify, send_file
import requests
import io
from PIL import Image, ImageDraw
import math
import polyline
from functools import lru_cache

app = Flask(__name__)

API_URL = "https://skitour.fr/sorties/ajax/chargeAllGPX.php"


@lru_cache(maxsize=2048)
def render_tile(z, x, y):

    if z < 8 or z > 16:
        return "", 204

    lat_1, lon_1 = num2deg(x, y, z)
    lat_2, lon_2 = num2deg(x + 1, y + 1, z)

    lon_min = min(lon_1, lon_2)
    lat_min = min(lat_1, lat_2)
    lon_max = max(lon_1, lon_2)
    lat_max = max(lat_1, lat_2)

    params = {
        "zone": f"{z},{lat_max},{lon_max},{lat_min},{lon_min}",
        "ski_min": 1,
        "ski_max": 4,
        "den_min": 0,
        "den_max": 5000,
        "month_min": 1,
        "month_max": 12,
    }

    try:
        response = requests.get(API_URL, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
    except Exception:
        data = {}

    tile_size = 256
    image = Image.new("RGBA", (tile_size, tile_size), (255, 255, 255, 0))
    draw = ImageDraw.Draw(image)

    if len(data) > 0:
        for entry in data.values():
            if "iti" in entry:
                coordinates = polyline.decode(entry["iti"])
                if coordinates:
                    draw_routes(
                        draw, coordinates, lon_min, lat_min, lon_max, lat_max, tile_size
                    )

    img_io = io.BytesIO()
    image.save(img_io, "PNG")
    return img_io.getvalue()  # Return raw bytes


@app.route("/tile/<int:z>/<int:x>/<int:y>.png")
def tile(z, x, y):
    png_bytes = render_tile(z, x, y)
    return send_file(io.BytesIO(png_bytes), mimetype="image/png")


def num2deg(x, y, z):
    n = 1 << z
    lon_deg = x / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * y / n)))
    lat_deg = math.degrees(lat_rad)
    return lat_deg, lon_deg


def draw_routes(draw, coordinates, lon_min, lat_min, lon_max, lat_max, tile_size):
    """Draws routes on the tile image."""

    def project(lat, lon):
        x = (lon - lon_min) / (lon_max - lon_min) * tile_size
        y = (1 - (lat - lat_min) / (lat_max - lat_min)) * tile_size
        return x, y

    projected_points = [project(lat, lon) for lat, lon in coordinates]
    draw.line(projected_points, fill=(0, 0, 255, 255), width=2)  # Blue line


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5010)
