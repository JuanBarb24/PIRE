"""Renderizado de pixel data DICOM a PNG para el visualizador web."""

from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from pydicom.dataset import Dataset
from pydicom.pixels import pixel_array
from pydicom.pixels.processing import apply_modality_lut, apply_voi_lut


class DicomRenderError(ValueError):
    """Indica que el pixel data no se pudo decodificar."""


class DicomImageRenderer:
    """Convierte una instancia de imagen DICOM en bytes PNG."""

    def render_png(
        self,
        dataset: Dataset,
        frame: int = 0,
        window_center: float | None = None,
        window_width: float | None = None,
        invert: bool = False,
        rotation: int = 0,
        flip_horizontal: bool = False,
        flip_vertical: bool = False,
        pixel_source: Path | None = None,
    ) -> bytes:
        """Renderiza un frame con opciones de visualizacion controladas.

        La ventana/nivel se aplica sobre los valores del pixel DICOM en el
        backend. Las transformaciones geometricas se mantienen opcionales para
        que el mismo renderer sirva a la API y al visor web.
        """
        try:
            frames = int(getattr(dataset, "NumberOfFrames", 1))
            if frame < 0 or frame >= frames:
                raise DicomRenderError(f"El frame debe estar entre 0 y {frames - 1}")
            if pixel_source is not None:
                pixels = pixel_array(str(pixel_source), index=frame)
            else:
                pixels = dataset.pixel_array
                if frames > 1:
                    pixels = pixels[frame]
            pixels = np.asarray(pixels)
            if window_center is not None or window_width is not None:
                if window_center is None or window_width is None or window_width <= 0:
                    raise DicomRenderError("window_center y window_width deben enviarse juntos; el ancho debe ser mayor que cero")
                pixels = apply_modality_lut(pixels, dataset)
                pixels = self._apply_window(pixels, window_center, window_width)
            else:
                # Respeta VOI LUT/WindowCenter/WindowWidth definidos por el
                # equipo cuando el usuario no solicita una ventana manual.
                pixels = apply_voi_lut(pixels, dataset)
            image = self._to_image(np.asarray(pixels), dataset)
            if invert:
                image = ImageOps.invert(image)
            if flip_horizontal:
                image = ImageOps.mirror(image)
            if flip_vertical:
                image = ImageOps.flip(image)
            rotation = rotation % 360
            if rotation:
                image = image.rotate(rotation, expand=True)
            output = BytesIO()
            image.save(output, format="PNG")
            return output.getvalue()
        except DicomRenderError:
            raise
        except Exception as exc:
            raise DicomRenderError(
                "No fue posible decodificar los pixeles; puede faltar un codec para la compresion DICOM."
            ) from exc

    @staticmethod
    def _apply_window(pixels: np.ndarray, center: float, width: float) -> np.ndarray:
        """Aplica la función de ventana lineal definida por DICOM PS3.3."""
        values = pixels.astype(np.float32)
        scaled = (values - (center - 0.5)) / (width - 1) + 0.5
        return np.clip(scaled * 255, 0, 255).astype(np.uint8)

    @staticmethod
    def _to_image(pixels: np.ndarray, dataset: Dataset) -> Image.Image:
        if pixels.dtype != np.uint8:
            pixels = pixels.astype(np.float32)
            minimum, maximum = float(pixels.min()), float(pixels.max())
            if maximum > minimum:
                pixels = (pixels - minimum) * 255 / (maximum - minimum)
            pixels = pixels.astype(np.uint8)
        if getattr(dataset, "PhotometricInterpretation", "") == "MONOCHROME1":
            pixels = 255 - pixels
        if pixels.ndim == 3 and pixels.shape[-1] == 3:
            return Image.fromarray(pixels)
        return Image.fromarray(pixels)
