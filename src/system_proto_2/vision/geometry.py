"""
Helper function to generalize creation of polygon
"""

def create_polygon(polygon: list[list[int]] | None) -> list[tuple[int, int]] | None:
    """
    Converts the polygon returned by the Vision model into the application's domain model.
    Input: polygon
        Polygon returned by the Vision model as [[x1, y1], [x2, y2], ...]
    Output: list[tuple[int, int]] | None
        Polygon represented as [(x1, y1), (x2, y2), ...]
    """

    if polygon is None:
        return None
    else:
        return [(int(point[0]), int(point[1])) for point in polygon]