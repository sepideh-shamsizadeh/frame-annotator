# Annotation JSON format (version 1)

All coordinates are floating-point **pixels in the original media resolution**, never display-scaled or normalized. Frame indices are zero-based. Boxes use `(x_min, y_min)` for the top-left and `(x_max, y_max)` for the bottom-right; maximum edges may equal the media width or height. Point coordinates must be inside the media extent. Empty frames are omitted.

```json
{
  "schema_version": 1,
  "media": {
    "filename": "sample.avi",
    "type": "video",
    "width": 1920,
    "height": 1080,
    "fps": 30.0,
    "frame_count": 120
  },
  "frames": [
    {
      "index": 7,
      "timestamp_seconds": 0.23333333333333334,
      "annotations": [
        {
          "id": "c8c96ef1-0190-4e2e-ad88-744cd1261e57",
          "label": "left-eye",
          "x": 812.5,
          "y": 351.0,
          "type": "point"
        },
        {
          "id": "ab66542d-e3e2-45fb-a675-60b8f6076a39",
          "label": "face",
          "x_min": 740.0,
          "y_min": 280.0,
          "x_max": 1010.0,
          "y_max": 620.0,
          "type": "bbox"
        }
      ]
    }
  ]
}
```

For images, set `type` to `image`, `frame_count` to `1`, `fps` and `timestamp_seconds` to `null`, and use index `0`. FPS must be positive for video. IDs must be unique throughout a project; the application generates UUIDs. The timestamp is `index / fps` for video. Import validates the schema version, media metadata, indices, timestamps, IDs and coordinate bounds. The imported metadata must match the currently open media. The default autosave is `<media filename>.annotations.json` next to that media; **File → Export JSON** can write a portable copy elsewhere.
