from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "pc" / "deck.ico"
SOURCES = [
    ROOT / "android" / "app" / "src" / "main" / "res" / "mipmap-xxxhdpi" / "ic.png",
    ROOT / "pc" / "web" / "touch.png",
]

images = []
for path in SOURCES:
    if path.is_file():
        with Image.open(path) as source:
            image = source.convert("RGBA")
            images.append((image.width * image.height, path, image.copy()))

if not images:
    raise SystemExit("Nenhuma imagem PNG de origem encontrada para gerar pc/deck.ico.")

_, source_path, image = max(images, key=lambda item: item[0])
image = ImageOps.fit(image, (256, 256), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
image.save(
    DEST,
    format="ICO",
    sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
)

with Image.open(DEST) as icon:
    sizes = sorted(icon.ico.sizes(), key=lambda size: size[0], reverse=True)
    if (256, 256) not in sizes:
        raise SystemExit(f"Ícone inválido: 256x256 não foi gravado. Tamanhos: {sizes}")

print(f"Ícone Windows preparado: {DEST}")
print(f"Imagem de origem: {source_path.relative_to(ROOT)}")
print(f"Tamanhos ICO: {sizes}")
