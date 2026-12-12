import asyncio
from io import BytesIO

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps
from starlette.concurrency import run_in_threadpool

MAX_PHOTOS = 5
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 20_000_000
_decoder = asyncio.Semaphore(1)


def _to_jpeg(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise HTTPException(422, "Разрешение фотографии превышает 20 мегапикселей.")
            if getattr(image, "is_animated", False):
                raise HTTPException(422, "Выберите фотографию без анимации.")
            image.thumbnail((2560, 2560), Image.Resampling.LANCZOS)
            ImageOps.exif_transpose(image, in_place=True)
            if image.has_transparency_data:
                background = Image.new("RGB", image.size, "white")
                rgba = image.convert("RGBA")
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            output = BytesIO()
            image.convert("RGB").save(output, "JPEG", quality=92)
            return output.getvalue()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise HTTPException(422, "Не удалось прочитать фото. Выберите JPEG, PNG или WebP.") from exc


async def read_photo(file: UploadFile) -> bytes:
    async with _decoder:
        data = await file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "Размер каждой фотографии должен быть не больше 5 МБ.")
        return await run_in_threadpool(_to_jpeg, data)
