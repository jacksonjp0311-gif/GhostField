# Detector Plugins

## Contract

A detector accepts a BGR NumPy frame and returns `ghostfield.models.Detection` objects.

```python
from ghostfield.models import BBox, Detection

class MyDetector:
    name = "my-detector-1.0"

    def detect(self, frame):
        return [
            Detection(
                bbox=BBox(x=10, y=20, w=100, h=80),
                label="tool",
                confidence=0.91,
                appearance=[0.1, 0.2, 0.3],
                metadata={"model_sha256": "..."},
            )
        ]
```

## Appearance vectors

Vectors may be color histograms, re-identification embeddings, or another stable representation. They must use a consistent dimension and normalization for a detector version.

Do not mix vectors from different models without version-aware comparison.

## ONNX adapter guidance

- Use `onnxruntime.InferenceSession` with explicit providers.
- Inspect model inputs rather than assuming names.
- Letterbox or resize exactly as the model expects.
- Preserve the scale and padding needed to map boxes back to the source frame.
- Apply class-aware confidence thresholds and non-maximum suppression.
- Store model version, checksum, input size, providers, and class map in metadata.

## Evaluation

A plugin should be tested on:

- stable lighting
- sudden lighting changes
- partial and full occlusion
- identical objects
- object exit and return
- crowded regions
- camera vibration
- reflections and shadows

Measure false appearances, false disappearances, identity switches, and missed zone transitions. Accuracy on a public object-detection benchmark alone does not establish spatial-memory quality.
