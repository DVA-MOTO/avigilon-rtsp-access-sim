from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"
WEB_PUBLIC = ROOT / "web-ui" / "public"
ASSETS.mkdir(parents=True, exist_ok=True)
WEB_PUBLIC.mkdir(parents=True, exist_ok=True)

SIZES = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]


def make_app_icon() -> Image.Image:
    """Avigilon-blue camera aperture + RFID card badge pulse icon."""
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Rounded dark-navy badge background with cobalt border
    d.rounded_rectangle([12, 12, 244, 244], radius=52, fill=(11, 20, 38, 255), outline=(59, 130, 246, 255), width=10)

    # Camera lens outer ring & iris
    d.ellipse([44, 44, 172, 172], fill=(23, 37, 68, 255), outline=(96, 165, 250, 255), width=10)
    d.ellipse([78, 78, 138, 138], fill=(37, 99, 235, 255), outline=(191, 219, 254, 255), width=6)
    d.ellipse([96, 94, 114, 112], fill=(255, 255, 255, 230))

    # Access badge card + emerald RFID pulse in bottom-right
    d.rounded_rectangle([136, 146, 224, 214], radius=14, fill=(16, 185, 129, 255), outline=(236, 253, 245, 255), width=6)
    d.rectangle([150, 166, 184, 176], fill=(6, 78, 59, 255))
    d.rectangle([150, 184, 208, 194], fill=(6, 78, 59, 255))
    return img


def make_tray_icon() -> Image.Image:
    """Service Control Manager shield + dual status bars icon."""
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # Rounded slate-navy background
    d.rounded_rectangle([12, 12, 244, 244], radius=52, fill=(15, 23, 42, 255), outline=(16, 185, 129, 255), width=10)

    # Security shield polygon
    shield = [(128, 36), (206, 68), (206, 134), (128, 218), (50, 134), (50, 68)]
    d.polygon(shield, fill=(30, 58, 138, 255), outline=(96, 165, 250, 255))

    # Two illuminated service rack bars inside shield (MediaMTX + Orchestrator)
    d.rounded_rectangle([80, 92, 176, 114], radius=6, fill=(52, 211, 153, 255))
    d.ellipse([156, 97, 168, 109], fill=(6, 78, 59, 255))

    d.rounded_rectangle([80, 128, 176, 150], radius=6, fill=(56, 189, 248, 255))
    d.ellipse([156, 133, 168, 145], fill=(12, 74, 110, 255))
    return img


def main() -> None:
    app_img = make_app_icon()
    tray_img = make_tray_icon()

    app_ico = ASSETS / "app_icon.ico"
    tray_ico = ASSETS / "tray_icon.ico"
    app_img.save(app_ico, format="ICO", sizes=SIZES)
    tray_img.save(tray_ico, format="ICO", sizes=SIZES)
    app_img.save(WEB_PUBLIC / "favicon.ico", format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    app_img.resize((64, 64), Image.Resampling.LANCZOS).save(WEB_PUBLIC / "icon-64.png", format="PNG")
    print(f"Generated {app_ico}, {tray_ico}, and WebUI favicons.")


if __name__ == "__main__":
    main()