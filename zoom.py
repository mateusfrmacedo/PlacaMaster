"""Área de leitura em frações do quadro original, independente da grade."""


def bounds(area, width, height):
    if area is None:
        return 0, 0, width, height
    l, t, r, b = area
    x = min(width - 1, max(0, round(l * width)))
    y = min(height - 1, max(0, round(t * height)))
    return (
        x,
        y,
        max(x + 1, min(width, round(r * width))),
        max(y + 1, min(height, round(b * height))),
    )


def crop(frame, area):
    if area is None:
        return frame
    h, w = frame.shape[:2]
    x, y, r, b = bounds(area, w, h)
    return frame[y:b, x:r]


def selection(start, end, width, height):
    x, r = sorted(min(width, max(0, p[0])) for p in (start, end))
    y, b = sorted(min(height, max(0, p[1])) for p in (start, end))
    if r - x < 12 or b - y < 12:
        return None
    return x / width, y / height, r / width, b / height
