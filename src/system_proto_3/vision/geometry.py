"""
Helper function to generalize creation of polygon
"""

def create_polygon(
    polygon: list[list[float]] | None,
) -> list[tuple[float, float]] | None:
    """
    Convert the polygon returned by the Vision model into the
    application's domain model.
    Input:
        polygon:
            Polygon represented as normalized coordinates:
            [
                [x1, y1],
                [x2, y2],
                ...
            ]
            Each x and y value is between 0.0 and 1.0.
    Output:
        list[tuple[float, float]] | None
            Polygon represented as:
            [
                (x1, y1),
                (x2, y2),
                ...
            ]
            Coordinates remain normalized.
    """

    if polygon is None:
        return None

    return [(float(point[0]), float(point[1]),) for point in polygon]
