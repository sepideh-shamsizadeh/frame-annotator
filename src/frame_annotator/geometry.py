"""Invertible media/canvas coordinate transformation."""

from dataclasses import dataclass


@dataclass
class ViewTransform:
    width: int
    height: int
    viewport_width: int
    viewport_height: int
    zoom: float = 1.0
    pan_x: float = 0.0
    pan_y: float = 0.0

    @property
    def scale(self) -> float:
        return min(self.viewport_width / self.width, self.viewport_height / self.height) * self.zoom

    @property
    def offset(self) -> tuple[float, float]:
        return ((self.viewport_width - self.width * self.scale) / 2 + self.pan_x,
                (self.viewport_height - self.height * self.scale) / 2 + self.pan_y)

    def to_canvas(self, x: float, y: float) -> tuple[float, float]:
        ox, oy = self.offset
        return ox + x * self.scale, oy + y * self.scale

    def to_image(self, x: float, y: float) -> tuple[float, float]:
        ox, oy = self.offset
        return (x - ox) / self.scale, (y - oy) / self.scale

    def contains(self, x: float, y: float) -> bool:
        ix, iy = self.to_image(x, y)
        return 0 <= ix < self.width and 0 <= iy < self.height

    def fit(self) -> None:
        self.zoom = 1.0
        self.pan_x = self.pan_y = 0.0
