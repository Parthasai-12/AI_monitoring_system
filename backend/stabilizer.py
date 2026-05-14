import cv2
import numpy as np


class FrameStabilizer:
    """ECC-based video stabilization to cancel camera shake."""

    def __init__(self):
        self.prev_gray = None
        self.warp_matrix = np.eye(2, 3, dtype=np.float32)
        self.criteria = (
            cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
            50,   # max iterations
            0.001  # epsilon
        )

    def stabilize(self, frame: np.ndarray) -> np.ndarray:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        if self.prev_gray is None:
            self.prev_gray = gray
            return frame

        try:
            _, warp = cv2.findTransformECC(
                self.prev_gray,
                gray,
                self.warp_matrix.copy(),
                cv2.MOTION_TRANSLATION,
                self.criteria
            )
            stabilized = cv2.warpAffine(
                frame, warp, (frame.shape[1], frame.shape[0]),
                flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP
            )
        except cv2.error:
            stabilized = frame

        self.prev_gray = gray
        return stabilized

    def reset(self):
        self.prev_gray = None
        self.warp_matrix = np.eye(2, 3, dtype=np.float32)
