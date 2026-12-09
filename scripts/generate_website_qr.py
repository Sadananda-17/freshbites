"""Generate high-resolution PNG and print-ready SVG QR codes for the live HTTPS URL."""
import os
import sys
from urllib.parse import urlparse


def main():
    if len(sys.argv) < 2:
        print("Usage: python scripts/generate_website_qr.py https://your-public-domain.com")
        sys.exit(1)

    url = sys.argv[1].strip()
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.netloc:
        print("ERROR: Website QR requires a valid public https:// URL.")
        sys.exit(1)
    if any(bad in parsed.netloc.lower() for bad in ("localhost", "127.0.0.1", "0.0.0.0")):
        print("ERROR: Do NOT generate the final stall QR for localhost or temporary local URLs.")
        sys.exit(1)

    import qrcode
    import qrcode.image.svg

    out_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "docs", "website_qr")
    os.makedirs(out_dir, exist_ok=True)

    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=24,
        border=4,
    )
    qr.add_data(url)
    qr.make(fit=True)

    png_path = os.path.join(out_dir, "freshbites_website_qr.png")
    img = qr.make_image(fill_color="#060914", back_color="#FFFFFF")
    img.save(png_path)

    svg_path = os.path.join(out_dir, "freshbites_website_qr.svg")
    svg_factory = qrcode.image.svg.SvgPathImage
    svg_img = qrcode.make(url, image_factory=svg_factory, box_size=20, border=4, error_correction=qrcode.constants.ERROR_CORRECT_H)
    svg_img.save(svg_path)

    print(f"Generated PNG: {png_path}")
    print(f"Generated SVG: {svg_path}")


if __name__ == "__main__":
    main()
