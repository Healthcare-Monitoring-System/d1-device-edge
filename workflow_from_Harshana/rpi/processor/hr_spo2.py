import time
import numpy as np

class Processor:
    def __init__(self):

        self.ir_samples = []
        self.red_samples = []

        self.window = 40
        self.MIN_IR = 100000

        self.bpm = 75  # slightly higher baseline

    def compute_spo2(self, red, ir):
        if ir <= 0:
            return None

        ratio = red / ir
        spo2 = 110 - (25 * ratio)

        return max(0, min(100, spo2))

    def process(self, red, ir):

        if ir < self.MIN_IR:
            self.ir_samples.clear()
            self.red_samples.clear()
            self.bpm = 75
            return None, None

        self.ir_samples.append(ir)
        self.red_samples.append(red)

        if len(self.ir_samples) > self.window:
            self.ir_samples.pop(0)
            self.red_samples.pop(0)

        arr_ir = np.array(self.ir_samples)
        arr_red = np.array(self.red_samples)

        spo2 = self.compute_spo2(np.mean(arr_red), np.mean(arr_ir))

        if len(arr_ir) >= self.window:

            norm = arr_ir / np.mean(arr_ir)

            variability = np.std(norm)

            # -----------------------------
            # FIX: stronger scaling + offset shift
            # -----------------------------
            estimated_bpm = 70 + (variability * 2600)

            # smoother response
            self.bpm = 0.8 * self.bpm + 0.2 * estimated_bpm

            # tighter physiological clamp
            self.bpm = max(60, min(120, self.bpm))

        return self.bpm, spo2