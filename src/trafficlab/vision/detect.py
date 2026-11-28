"""Video -> tracks.parquet (WS1). Detector + tracker only; no traffic logic here.

Ultralytics YOLO + ByteTrack on Apple MPS. The video is sampled every `stride` frames: turning counts and
queues do not need 30 fps, and it cuts processing time 3x.
Licence: ultralytics is AGPL-3.0. Fine for the hackathon; replace before commercial use.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from trafficlab.contracts import TRACK_COLUMNS, Site

COCO_VEHICLES = {2: "car", 3: "motorcycle", 5: "bus", 7: "truck"}


def homography(site: Site) -> np.ndarray | None:
    import cv2
    cam = site.camera
    if cam is None or len(cam.image_points_px) < 4 or len(cam.image_points_px) != len(cam.world_points_m):
        return None
    matrix, _ = cv2.findHomography(np.array(cam.image_points_px, np.float32), np.array(cam.world_points_m, np.float32))
    return matrix


def track_video(video: Path, site: Site, out: Path, weights: str = "yolo11s.pt", stride: int = 3, imgsz: int = 960) -> Path:
    import cv2
    import torch
    from ultralytics import YOLO

    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS)
    capture.release()
    if not fps:
        raise RuntimeError(f"cannot read {video}")
    device = "mps" if torch.backends.mps.is_available() else "cpu"
    matrix = homography(site)
    rows = []
    results = YOLO(weights).track(source=str(video), stream=True, tracker="bytetrack.yaml", classes=list(COCO_VEHICLES),
                                  imgsz=imgsz, vid_stride=stride, device=device, verbose=False)
    for i, result in enumerate(results):
        boxes = result.boxes
        if boxes is None or boxes.id is None:
            continue
        frame = i * stride
        xyxy = boxes.xyxy.cpu().numpy()
        foot = np.stack([(xyxy[:, 0] + xyxy[:, 2]) / 2, xyxy[:, 3]], axis=1)  # bottom-centre = ground contact
        world = cv2.perspectiveTransform(foot[None].astype(np.float32), matrix)[0] if matrix is not None else np.full_like(foot, np.nan)
        for j, track_id in enumerate(boxes.id.int().tolist()):
            rows.append((frame, frame / fps, track_id, COCO_VEHICLES[int(boxes.cls[j])], float(boxes.conf[j]), foot[j, 0], foot[j, 1],
                         xyxy[j, 2] - xyxy[j, 0], xyxy[j, 3] - xyxy[j, 1], world[j, 0], world[j, 1]))
    out.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=TRACK_COLUMNS).to_parquet(out, index=False)
    return out
